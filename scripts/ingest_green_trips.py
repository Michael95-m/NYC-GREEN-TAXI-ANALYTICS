"""Download, stage, and load one monthly NYC TLC Green Taxi Parquet file."""

import argparse
import hashlib
import os
import re
import shutil
import urllib.request
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data"
TLC_BASE_URL = "https://d37ci6vzurychx.cloudfront.net/trip-data"
RAW_SCHEMA = "NYC_TAXI.RAW"
TLC_FILENAME = re.compile(r"green_tripdata_[0-9]{4}-(0[1-9]|1[0-2])\.parquet")
REQUIRED_TRIP_COLUMNS = {"VENDORID", "LPEP_PICKUP_DATETIME", "LPEP_DROPOFF_DATETIME", "FARE_AMOUNT"}


def parquet_is_valid(path: Path) -> bool:
    """Check that a local file has Parquet header and footer markers."""
    if not path.is_file() or path.stat().st_size < 8:
        return False

    # Parquet files have a PAR1 marker at both ends.
    with path.open("rb") as file:
        starts_with_magic = file.read(4) == b"PAR1"
        file.seek(-4, 2)
        ends_with_magic = file.read(4) == b"PAR1"
        return starts_with_magic and ends_with_magic


def download_month(month: str, *, refresh: bool = False) -> Path:
    """Reuse or download the TLC file for a month into the local data folder."""
    filename = f"green_tripdata_{month}.parquet"
    destination = DATA_DIR / filename

    # Reuse a valid local file when the command is run again.
    if not refresh and parquet_is_valid(destination):
        print(f"Using existing file: {destination}")
        return destination

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    url = f"{TLC_BASE_URL}/{filename}"

    # Download to a temporary path before moving the checked file into place.
    with TemporaryDirectory(dir=DATA_DIR) as download_dir:
        temporary = Path(download_dir) / filename
        urllib.request.urlretrieve(url, temporary)
        if not parquet_is_valid(temporary):
            raise ValueError(f"Downloaded file is not Parquet: {url}")
        temporary.replace(destination)

    print(f"Downloaded: {destination}")
    return destination


def connect_to_snowflake():
    """Connect using the service account and credentials from the environment."""
    import snowflake.connector

    required = ("SNOWFLAKE_ACCOUNT", "SNOWFLAKE_PRIVATE_KEY_PATH")
    missing = [name for name in required if not os.environ.get(name)]
    if missing:
        raise ValueError(f"Missing environment variable(s): {', '.join(missing)}")

    connection_options = {
        "account": os.environ["SNOWFLAKE_ACCOUNT"],
        "user": "DBT_NYC_TAXI",
        "role": "DBT_NYC_TAXI_ROLE",
        "warehouse": "DBT_TAXI_WH",
        "private_key_file": os.environ["SNOWFLAKE_PRIVATE_KEY_PATH"],
    }
    passphrase = os.environ.get("DBT_ENV_SECRET_NYC_TAXI_KEY_PASSPHRASE")
    if passphrase:
        # Connector 4.x uses this parameter to decrypt the private key file.
        connection_options["private_key_file_pwd"] = passphrase

    return snowflake.connector.connect(**connection_options)


def upload_to_stage(path: Path) -> None:
    """Upload the downloaded file to the project's Snowflake internal stage."""

    with connect_to_snowflake() as connection:
        with connection.cursor() as cursor:
            put_file(cursor, path, f"@{RAW_SCHEMA}.TLC_STAGE", allow_existing=True)


def put_file(cursor, path: Path, stage: str, *, allow_existing: bool = False) -> None:
    """Upload exactly one file to a stage path constructed by the loader."""
    file_uri = path.resolve().as_uri().replace("'", "''")
    cursor.execute(
        f"PUT '{file_uri}' {stage} AUTO_COMPRESS = FALSE OVERWRITE = FALSE"
    )
    rows = cursor.fetchall()
    allowed = ("UPLOADED", "SKIPPED") if allow_existing else ("UPLOADED",)
    if len(rows) != 1 or rows[0][6] not in allowed:
        raise RuntimeError(f"Stage upload failed for {path.name}: {rows}")
    print(f"Stage upload: {path.name} ({rows[0][6]})")


def inspect_batch(cursor, raw_schema: str, filename: str, checksum: str) -> tuple[bool, int]:
    """Decide whether the same revision is present and count any existing raw rows."""
    cursor.execute(
        f"SELECT FILE_SHA256, ROW_COUNT FROM {raw_schema}.INGESTION_LOG "
        "WHERE SOURCE_FILENAME = %s",
        (filename,),
    )
    records = cursor.fetchall()
    if len(records) > 1:
        raise RuntimeError(f"Duplicate ledger entries for {filename}")
    if records and records[0][0] != checksum:
        raise RuntimeError(f"Revision detected for {filename}. Use the corrected-file procedure.")

    cursor.execute(
        f"""
        SELECT COUNT(*), COUNT(DISTINCT SOURCE_FILE_ROW_NUMBER),
               COUNT(CASE WHEN SOURCE_FILENAME = %s THEN 1 END)
        FROM {raw_schema}.GREEN_TRIPS
        WHERE SPLIT_PART(SOURCE_FILENAME, '/', -1) = %s
        """,
        (filename, filename),
    )
    row_count, distinct_positions, canonical_rows = cursor.fetchone()
    if row_count != canonical_rows or row_count != distinct_positions:
        raise RuntimeError(f"Unexpected paths, duplicate or missing row numbers for {filename} in raw")
    if records and row_count != records[0][1]:
        raise RuntimeError(f"Raw row count differs from the ledger for {filename}")
    return bool(records), row_count


def copy_candidate(cursor, raw_schema: str, candidate: Path, stage: str) -> int:
    """Stage the exact candidate and validate it in a fresh session table."""
    put_file(cursor, candidate, stage)
    cursor.execute(
        f"""
        SELECT COLUMN_NAME FROM TABLE(INFER_SCHEMA(
            LOCATION => '{stage}',
            FILE_FORMAT => '{raw_schema}.TLC_PARQUET',
            FILES => (%s),
            IGNORE_CASE => TRUE
        ))
        """,
        (candidate.name,),
    )
    missing = REQUIRED_TRIP_COLUMNS - {row[0] for row in cursor.fetchall()}
    if missing:
        raise RuntimeError(f"Candidate is missing TLC trip columns: {', '.join(sorted(missing))}")
    cursor.execute(
        f"CREATE TEMP TABLE {raw_schema}.GREEN_TRIPS_CANDIDATE LIKE {raw_schema}.GREEN_TRIPS"
    )
    cursor.execute(
        f"""
        COPY INTO {raw_schema}.GREEN_TRIPS_CANDIDATE
          FROM {stage}
          FILES = (%s)
          FILE_FORMAT = (FORMAT_NAME = '{raw_schema}.TLC_PARQUET')
          MATCH_BY_COLUMN_NAME = CASE_INSENSITIVE
          INCLUDE_METADATA = (
            SOURCE_FILENAME = METADATA$FILENAME,
            SOURCE_FILE_ROW_NUMBER = METADATA$FILE_ROW_NUMBER
          )
          ON_ERROR = ABORT_STATEMENT
        """,
        (candidate.name,),
    )
    columns = [column.name.lower() for column in cursor.description]
    results = [dict(zip(columns, row)) for row in cursor.fetchall()]
    if len(results) != 1 or results[0].get("status") != "LOADED":
        raise RuntimeError(f"Candidate COPY did not load exactly one file: {results}")

    cursor.execute(
        f"""
        SELECT COUNT(*), COUNT(DISTINCT SOURCE_FILE_ROW_NUMBER)
        FROM {raw_schema}.GREEN_TRIPS_CANDIDATE
        """
    )
    row_count, distinct_positions = cursor.fetchone()
    if row_count == 0 or row_count != distinct_positions or row_count != results[0]["rows_loaded"]:
        raise RuntimeError(f"Invalid candidate row count or file row numbers for {candidate.name}")
    return row_count


def verify_existing_batch(cursor, raw_schema: str, filename: str) -> None:
    """Require equal row values before recording a checksum for a legacy batch."""
    cursor.execute(
        f"""
        WITH existing AS (
            SELECT * FROM {raw_schema}.GREEN_TRIPS WHERE SOURCE_FILENAME = %s
        ), candidate AS (
            SELECT * REPLACE (%s AS SOURCE_FILENAME)
            FROM {raw_schema}.GREEN_TRIPS_CANDIDATE
        ), missing_from_raw AS (
            SELECT * FROM candidate MINUS SELECT * FROM existing
        ), missing_from_candidate AS (
            SELECT * FROM existing MINUS SELECT * FROM candidate
        )
        SELECT EXISTS (SELECT 1 FROM missing_from_raw)
            OR EXISTS (SELECT 1 FROM missing_from_candidate)
        """,
        (filename, filename),
    )
    if cursor.fetchone()[0]:
        raise RuntimeError(
            f"Candidate differs from the existing raw batch for {filename}. "
            "Use the corrected-file procedure."
        )


def load_into_raw(path: Path, *, raw_schema: str = RAW_SCHEMA) -> None:
    """Publish a new batch and its checksum together, or verify a previous load."""
    filename = path.name
    if not TLC_FILENAME.fullmatch(filename):
        raise ValueError(f"Unexpected TLC filename: {filename}")
    if not re.fullmatch(r"[A-Z][A-Z0-9_]*\.[A-Z][A-Z0-9_]*", raw_schema):
        raise ValueError("Expected an unquoted Snowflake database and schema")

    # Hash and upload a private snapshot so both operations use the same bytes.
    with TemporaryDirectory() as snapshot_dir:
        candidate = Path(snapshot_dir) / filename
        shutil.copyfile(path, candidate)
        with candidate.open("rb") as source:
            checksum = hashlib.file_digest(source, "sha256").hexdigest()
        stage = f"@{raw_schema}.TLC_STAGE/ingest/{checksum}/{uuid4().hex}/"

        with connect_to_snowflake() as connection, connection.cursor() as cursor:
            already_loaded, _ = inspect_batch(cursor, raw_schema, filename, checksum)
            if already_loaded:
                print(f"Raw load: {filename} (ALREADY_LOADED), rows loaded: 0")
                return
            row_count = copy_candidate(cursor, raw_schema, candidate, stage)

            # Stage and create the temporary table before the DML transaction.
            cursor.execute("BEGIN")
            try:
                # Serialize writers before checking the ledger again.
                cursor.execute(
                    f"UPDATE {raw_schema}.INGESTION_LOCK "
                    "SET LOCK_VERSION = LOCK_VERSION + 1 WHERE LOCK_ID = 1"
                )
                if cursor.rowcount != 1:
                    raise RuntimeError("Expected one ingestion lock row")
                already_loaded, existing_count = inspect_batch(cursor, raw_schema, filename, checksum)
                if already_loaded:
                    connection.rollback()
                    print(f"Raw load: {filename} (ALREADY_LOADED), rows loaded: 0")
                    return

                if existing_count:
                    verify_existing_batch(cursor, raw_schema, filename)
                    action, inserted = "REGISTERED_EXISTING", 0
                else:
                    cursor.execute(
                        f"""
                        INSERT INTO {raw_schema}.GREEN_TRIPS
                        SELECT * REPLACE (%s AS SOURCE_FILENAME)
                        FROM {raw_schema}.GREEN_TRIPS_CANDIDATE
                        """,
                        (filename,),
                    )
                    if cursor.rowcount != row_count:
                        raise RuntimeError(f"Published row count differs from the candidate for {filename}")
                    action, inserted = "LOADED", row_count

                cursor.execute(
                    f"""
                    INSERT INTO {raw_schema}.INGESTION_LOG
                        (SOURCE_FILENAME, FILE_SHA256, ROW_COUNT, LOAD_ACTION, STAGE_PATH)
                    VALUES (%s, %s, %s, %s, %s)
                    """,
                    (filename, checksum, row_count, action, f"{stage}{filename}"),
                )
                connection.commit()
            except Exception:
                connection.rollback()
                raise
            print(f"Raw load: {filename} ({action}), rows loaded: {inserted}")


def main() -> None:
    """Validate the month and run the requested download, upload, and load steps."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("month", help="TLC file month in YYYY-MM format")
    parser.add_argument("--upload", action="store_true", help="upload the file to Snowflake after downloading")
    parser.add_argument("--load", action="store_true", help="upload and load the file into RAW.GREEN_TRIPS")
    parser.add_argument("--refresh-download", action="store_true", help="fetch the current TLC file instead of reusing the local copy")
    args = parser.parse_args()

    # Check the month before using it in a filename or URL.
    try:
        year, month = args.month.split("-")
        if len(year) != 4 or len(month) != 2 or not year.isdigit() or not month.isdigit() or not 1 <= int(month) <= 12:
            raise ValueError
    except ValueError:
        parser.error("month must be in YYYY-MM format, such as 2026-08")

    path = download_month(args.month, refresh=args.refresh_download)
    print(f"File size: {path.stat().st_size:,} bytes")
    if args.load:
        load_into_raw(path)
    elif args.upload:
        upload_to_stage(path)


if __name__ == "__main__":
    main()

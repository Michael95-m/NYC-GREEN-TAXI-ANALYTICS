"""Download, stage, and load one monthly NYC TLC Green Taxi Parquet file."""

import argparse
import os
import urllib.request
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data"
TLC_BASE_URL = "https://d37ci6vzurychx.cloudfront.net/trip-data"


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


def download_month(month: str) -> Path:
    """Reuse or download the TLC file for a month into the local data folder."""
    filename = f"green_tripdata_{month}.parquet"
    destination = DATA_DIR / filename

    # Reuse a valid local file when the command is run again.
    if parquet_is_valid(destination):
        print(f"Using existing file: {destination}")
        return destination

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_suffix(".parquet.part")
    url = f"{TLC_BASE_URL}/{filename}"

    # Download to a temporary path before moving the checked file into place.
    try:
        urllib.request.urlretrieve(url, temporary)
        if not parquet_is_valid(temporary):
            raise ValueError(f"Downloaded file is not Parquet: {url}")
        temporary.replace(destination)
    finally:
        temporary.unlink(missing_ok=True)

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

    # Keep the original Parquet name so the existing COPY statement can find it.
    file_uri = path.resolve().as_uri().replace("'", "''")
    with connect_to_snowflake() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                f"PUT '{file_uri}' @NYC_TAXI.RAW.TLC_STAGE "
                "AUTO_COMPRESS = FALSE OVERWRITE = FALSE"
            )
            for row in cursor.fetchall():
                status = row[6]
                if status not in ("UPLOADED", "SKIPPED"):
                    raise RuntimeError(f"Stage upload failed for {row[0]}: {status}: {row[7]}")
                print(f"Stage upload: {row[0]} -> {row[1]} ({status})")


def load_into_raw(path: Path) -> None:
    """Copy this month's staged file into RAW.GREEN_TRIPS with source metadata."""
    with connect_to_snowflake() as connection:
        with connection.cursor() as cursor:
            # Limit the load to this file and retain its original row identifiers.
            cursor.execute(
                """
                COPY INTO NYC_TAXI.RAW.GREEN_TRIPS
                  FROM @NYC_TAXI.RAW.TLC_STAGE
                  FILES = (%s)
                  FILE_FORMAT = (FORMAT_NAME = 'NYC_TAXI.RAW.TLC_PARQUET')
                  MATCH_BY_COLUMN_NAME = CASE_INSENSITIVE
                  INCLUDE_METADATA = (
                    SOURCE_FILENAME = METADATA$FILENAME,
                    SOURCE_FILE_ROW_NUMBER = METADATA$FILE_ROW_NUMBER
                  )
                  ON_ERROR = ABORT_STATEMENT
                """,
                (path.name,),
            )
            # COPY can return a summary instead of file details on a repeat run.
            columns = [column[0].lower() for column in cursor.description]
            for row in cursor.fetchall():
                result = dict(zip(columns, row))
                if "file" in result:
                    # An already loaded file is an expected outcome on a repeat run.
                    already_loaded = (
                        result["status"] == "LOAD_SKIPPED"
                        and result.get("first_error") == "File was loaded before."
                        and result.get("rows_loaded") == 0
                    )
                    if result["status"] != "LOADED" and not already_loaded:
                        raise RuntimeError(f"Raw load failed: {result}")
                    print(f"Raw load: {result['file']} ({result['status']}), "
                          f"rows loaded: {result['rows_loaded']}")
                else:
                    print(f"Raw load: {result}")


def main() -> None:
    """Validate the month and run the requested download, upload, and load steps."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("month", help="TLC file month in YYYY-MM format")
    parser.add_argument("--upload", action="store_true", help="upload the file to Snowflake after downloading")
    parser.add_argument("--load", action="store_true", help="upload and load the file into RAW.GREEN_TRIPS")
    args = parser.parse_args()

    # Check the month before using it in a filename or URL.
    try:
        year, month = args.month.split("-")
        if len(year) != 4 or len(month) != 2 or not year.isdigit() or not month.isdigit() or not 1 <= int(month) <= 12:
            raise ValueError
    except ValueError:
        parser.error("month must be in YYYY-MM format, such as 2026-08")

    path = download_month(args.month)
    print(f"File size: {path.stat().st_size:,} bytes")
    if args.upload or args.load:
        upload_to_stage(path)
    if args.load:
        load_into_raw(path)


if __name__ == "__main__":
    main()

# NYC Green Taxi project progress

**Current checkpoint (2026-12-07).** All eight original milestones are complete. The September baseline and August backfill were verified and merged in [PR #12](https://github.com/Michael95-m/NYC-GREEN-TAXI-ANALYTICS/pull/12). The monthly Python ingestion command has now loaded July; raw, staging, and fact each contain 41,252 July-file rows (user-reported). Repeat ingestion loaded zero rows (user-reported), and the local repeat dbt artifact confirms zero fact rows affected, 34 results, and no failures.

**Next action.** The monthly loader and Airflow setup are merged in [PR #15](https://github.com/Michael95-m/NYC-GREEN-TAXI-ANALYTICS/pull/15). The [CI workflow](ci.md) is implemented on `codex/github-actions-ci`, and its commands passed locally using a placeholder profile. Commit, push, and open a PR to verify the GitHub-hosted run.

## Original milestones

- [x] 1. Project setup — configure uv, dbt Core, and the profile template.
- [x] 2. Snowflake setup — create the warehouse, database, schemas, user, and role.
- [x] 3. Raw ingestion — load the September 2026 Green Taxi file and TLC zone lookup.
- [x] 4. Staging — standardize column names and timestamps and retain source record identity.
- [x] 5. Core models — build one fact row per trip record and one dimension row per location ID.
- [x] 6. Data quality — verify keys, counts, zone matches, and trip timing.
- [x] 7. Reporting — build the daily mart and Metabase dashboard. The [pickup activity extension](https://github.com/Michael95-m/NYC-GREEN-TAXI-ANALYTICS/pull/9) added zone, hour, and borough reporting.
- [x] 8. Incremental loading — baseline, August backfill, repeat-run verification, and isolated full rebuild completed in [PR #12](https://github.com/Michael95-m/NYC-GREEN-TAXI-ANALYTICS/pull/12).

## 1. Review and merge the model standards

- [x] Document each model's grain, each reporting measure, and eligibility rules for averages. See [model conventions](../nyc_taxi_analytics/README.md#model-conventions).
- [x] Reconcile pickup activity to the trip fact at pickup date × hour × original location ID. Run the full development build.
- [x] Compare the [daily count check](../nyc_taxi_analytics/tests/assert_rpt_pickup_activity_counts_match_daily.sql) with the [pickup activity check](../nyc_taxi_analytics/tests/assert_rpt_green_taxi_pickup_activity_matches_fact.sql). Explain which one detects shifting 20 trips from 08:00 to 09:00 on the same day.
- [x] Commit, review, and merge the standardization branch. [PR #10](https://github.com/Michael95-m/NYC-GREEN-TAXI-ANALYTICS/pull/10).

## 2. Capture the September baseline

- [x] Create `feat/incremental-loading` from updated `main` after the standards merge.
- [x] Populate the September baseline row below with fresh counts grouped by source filename. The initial load recorded 46,676 September file records. Some pickup dates fall outside the file month.
- [x] Trace a record through raw, staging, and fact using `source_filename` and `source_file_row_number`. August file row 1 has pickup timestamp `2026-08-01 00:50:34` in all three layers (user-reported). The post-backfill distinct-key counts below equal the fact row counts.

| Run | Source file | Raw rows | Staging rows | Fact rows | Distinct fact keys |
| --- | --- | ---: | ---: | ---: | ---: |
| Baseline | September | 46,676 | 46,676 | 46,676 | — |
| After August backfill | September | 46,676 | 46,676 | 46,676 | 46,676 |
| After August backfill | August | 40,687 | 40,687 | 40,687 | 40,687 |
| After repeat load and build | September | 46,676 | 46,676 | 46,676 | 46,676 |
| After repeat load and build | August | 40,687 | 40,687 | 40,687 | 40,687 |

## 3. Backfill an older month

[August upload, load, and verification SQL](../sql/raw/03_backfill_green_trips_2026_08.sql). August was loaded and the subsequent dbt build passed (user-reported).

- [x] Configure `fct_trips` as incremental with `trip_key` as its unique key. Treat monthly files as immutable and select unseen source record identities on incremental runs. A latest-pickup-date cutoff would miss older arrivals.
- [x] Build the September-only incremental fact and compare it with the baseline before adding August.
- [x] Separate the repeatable trip-file load from [one-time raw setup](../sql/raw/02_load_raw_data.sql). Upload the [August 2026 file](https://d37ci6vzurychx.cloudfront.net/trip-data/green_tripdata_2026-08.parquet) and load it into the existing raw table.
- [x] Build the incremental fact and rebuild both reporting tables. Record counts for both files. Confirm August is present, the September file count is stable, and reconciliation tests pass.
- [x] Document how to reprocess a corrected file or refresh historical zone labels. Selecting unseen identities alone will leave previously processed records untouched.

## 4. Prove the pipeline can be rerun

The August file contributed no September pickups. Twelve trips had September drop-offs, including two with unusually long recorded durations of 1,388 and 2,321 minutes. The repeat August COPY loaded zero rows (user-reported). The repeat fact merge affected zero rows, and all 28 dbt tests passed. File counts after both repeats are recorded above.

- [x] **Rerun dbt with the same inputs.** Counts, distinct keys, and reporting totals stay the same.
- [x] **Repeat the August file load.** Each filename and row-number pair still appears once in raw. Record the repeat-load counts above.
- [x] **Run a full rebuild in a separate development schema.** Compare trip keys and reporting metrics against the incremental build in both directions. Both comparisons return zero differences.
  Full rebuild in `DEV_REBUILD_20261206135959`: all 34 steps passed. Bidirectional EXCEPT found zero differing fact rows. Before currency normalization, 2 daily and 304 pickup activity rows differed per side. At USD cent precision, both reports matched in both directions with every other column compared exactly.
- [x] **Reopen the September dashboard.** The pickup-date filter still covers September. Trace any changed September totals to trips in the incoming file.
- [x] Add measured before/after/rerun counts and the full-rebuild comparison result to the root README. Mark milestone 8 complete once the incremental work is merged.

## Follow-up after milestone 8

- [x] Automate monthly ingestion with a command that accepts a year and month, downloads the TLC file, loads it, and reports the filename and row count. July 2026 loaded 41,252 rows.
- [x] Verify the command on an already-loaded month and record the result. July rerun: stage `SKIPPED`, raw `LOAD_SKIPPED`, zero rows loaded. Repeat dbt build: zero fact rows affected, 34 results, no failures.
- [x] Document required grants, environment loading, monthly commands, and verification in the [ingestion guide](ingestion.md).
- [x] Add Airflow orchestration for the monthly ingestion and dbt build. The image build and DAG import passed. Manual July run `manual__2026-12-07T04:57:53.819838+00:00` succeeded after repairing download-volume ownership: stage `SKIPPED`, raw `LOAD_SKIPPED` with zero rows loaded, zero fact rows affected, 34 dbt results and no failures. Verified from Airflow task logs and the container's dbt artifact.
- [ ] Add GitHub Actions checks for pull requests. The workflow validates locked dependencies, Python and shell syntax, Compose configuration, and dbt parsing without Snowflake credentials. Local checks passed; GitHub-hosted verification is pending.

# NYC Green Taxi project progress

**Current checkpoint (2026-12-06).** Seven of the eight original milestones are complete. Model standardization is implemented locally on `codex/standardize-taxi-models`. The latest Snowflake development build passed all 34 steps (6 models, 27 data tests, 1 unit test).

**Next action.** Merge standardization through a pull request. Update this tracker in the same PR as each completed step. Record measured counts or a link to the build or PR beside the relevant checkbox.

## Original milestones

- [x] 1. Project setup — configure uv, dbt Core, and the profile template.
- [x] 2. Snowflake setup — create the warehouse, database, schemas, user, and role.
- [x] 3. Raw ingestion — load the September 2026 Green Taxi file and TLC zone lookup.
- [x] 4. Staging — standardize column names and timestamps and retain source record identity.
- [x] 5. Core models — build one fact row per trip record and one dimension row per location ID.
- [x] 6. Data quality — verify keys, counts, zone matches, and trip timing.
- [x] 7. Reporting — build the daily mart and Metabase dashboard. The [pickup activity extension](https://github.com/Michael95-m/NYC-GREEN-TAXI-ANALYTICS/pull/9) added zone, hour, and borough reporting.
- [ ] 8. Incremental loading — complete the baseline, backfill, and verification steps below.

## 1. Review and merge the model standards

- [x] Document each model's grain, each reporting measure, and eligibility rules for averages. See [model conventions](../nyc_taxi_analytics/README.md#model-conventions).
- [x] Reconcile pickup activity to the trip fact at pickup date × hour × original location ID. Run the full development build.
- [x] Compare the [daily count check](../nyc_taxi_analytics/tests/assert_rpt_pickup_activity_counts_match_daily.sql) with the [pickup activity check](../nyc_taxi_analytics/tests/assert_rpt_green_taxi_pickup_activity_matches_fact.sql). Explain which one detects shifting 20 trips from 08:00 to 09:00 on the same day.
- [ ] Commit, review, and merge the standardization branch. Record the PR here.

## 2. Capture the September baseline

- [ ] Create `feat/incremental-loading` from updated `main` after the standards merge.
- [ ] Populate the September baseline row below with fresh counts grouped by source filename. The initial load recorded 46,676 September file records. Some pickup dates fall outside the file month.
- [ ] Trace a record through raw, staging, and fact using `source_filename` and `source_file_row_number`. Confirm the fact has one distinct `trip_key` per record.

| Run | Source file | Raw rows | Staging rows | Fact rows | Distinct fact keys |
| --- | --- | ---: | ---: | ---: | ---: |
| Baseline | September | — | — | — | — |
| After August backfill | September | — | — | — | — |
| After August backfill | August | — | — | — | — |
| After repeat load and build | September | — | — | — | — |
| After repeat load and build | August | — | — | — | — |

## 3. Backfill an older month

- [ ] Configure `fct_trips` as incremental with `trip_key` as its unique key. Treat monthly files as immutable and select unseen source record identities on incremental runs. A latest-pickup-date cutoff would miss older arrivals.
- [ ] Build the September-only incremental fact and compare it with the baseline before adding August.
- [ ] Separate the repeatable trip-file load from [one-time raw setup](../sql/raw/02_load_raw_data.sql). Upload the [August 2026 file](https://d37ci6vzurychx.cloudfront.net/trip-data/green_tripdata_2026-08.parquet) and load it into the existing raw table.
- [ ] Build the incremental fact and rebuild both reporting tables. Record counts for both files. Confirm August is present, the September file count is stable, and reconciliation tests pass.
- [ ] Document how to reprocess a corrected file or refresh historical zone labels. Selecting unseen identities alone will leave previously processed records untouched.

## 4. Prove the pipeline can be rerun

- [ ] **Rerun dbt with the same inputs.** Counts, distinct keys, and reporting totals stay the same.
- [ ] **Repeat the August file load.** Each filename and row-number pair still appears once in raw. Record the repeat-load counts above.
- [ ] **Run a full rebuild in a separate development schema.** Compare trip keys and reporting metrics against the incremental build in both directions. Both comparisons return zero differences.
- [ ] **Reopen the September dashboard.** The pickup-date filter still covers September. Trace any changed September totals to trips in the incoming file.
- [ ] Add measured before/after/rerun counts and the full-rebuild comparison result to the root README. Mark milestone 8 complete once the incremental work is merged.

## Follow-up after milestone 8

- [ ] Automate monthly ingestion with a command that accepts a year and month, downloads the TLC file, loads it, and reports the filename and row count.
- [ ] Verify the command on an already-loaded month and record the result. The existing file should contribute zero additional raw records.

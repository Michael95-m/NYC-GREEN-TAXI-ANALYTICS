# NYC Green Taxi project progress

**Pause checkpoint (2026-12-09).** The eight original milestones and the ingestion, Airflow, and CI extensions are complete. The portfolio pipeline and dashboard are already usable.

- The Metabase exposure was validated and merged in [PR #19](https://github.com/Michael95-m/NYC-GREEN-TAXI-ANALYTICS/pull/19).
- The follow-up adds the README walkthrough, four TLC code lookups, and the [payment mix analysis](../nyc_taxi_analytics/analyses/payment_mix_by_pickup_borough.sql). The analysis is exploratory and the dashboard still uses its two reporting models.
- The isolated lookup build reconciled all 172,778 trip records. After the DEV refresh, the payment check confirmed 28,056 missing payment codes and 2 records explicitly coded unknown. The three existing invalid timestamp records still raise a warning.
- On return, start with explicit duration quality flags. Model contracts, SQLFluff, and Cortex Analyst remain planned.

**Baseline handoff.** The monthly loader and Airflow setup are merged in [PR #15](https://github.com/Michael95-m/NYC-GREEN-TAXI-ANALYTICS/pull/15), and the CI workflow is merged in [PR #16](https://github.com/Michael95-m/NYC-GREEN-TAXI-ANALYTICS/pull/16). June's new-month Airflow load and repeat run are verified below.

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
- [x] Add GitHub Actions checks for pull requests. The workflow validates locked dependencies, Python and shell syntax, Compose configuration, and dbt parsing without Snowflake credentials. Local checks and the [first GitHub-hosted run](https://github.com/Michael95-m/NYC-GREEN-TAXI-ANALYTICS/actions/runs/47780429879) passed; PR #16 is merged.
- [x] Verify an unseen month through Airflow, then repeat it. June's results are recorded below.

## June 2026 Airflow verification

Evidence: local Airflow task logs, the container's `target/run_results.json`,
and read-only Snowflake queries. Both loads used `green_tripdata_2026-06.parquet`.

| Check | Result |
| --- | --- |
| First Airflow ingestion | `LOADED`, 44,163 rows |
| Raw / staging / fact counts after the first build | 44,163 / 44,163 / 44,163 |
| Repeat Airflow ingestion | `LOAD_SKIPPED`, 0 rows loaded |
| Repeat fact build | `rows_affected: 0` |
| Repeat dbt results | 6 successful models, 27 passing tests, 1 warning test, no failures |

First run: `manual__2026-12-07T08:33:04.040537+00:00`.
Repeat run: `manual__2026-12-07T08:36:40.562700+00:00`.
Repeat dbt artifact generated at `2026-12-07T08:37:22.013125Z`.

The `warn_fct_trips_dropoff_before_pickup` test flagged June-file rows
`39904`, `41337`, and `41387`. Each has a drop-off earlier than pickup.
The warning remains on repeat builds because the records remain in the fact.
The pickup activity report excludes these invalid durations from its duration
sum and eligible duration count. Source records and timestamps are preserved.

Inspected all four saved Metabase chart queries: each filters pickup dates
from September 1 through September 30, 2026. Snowflake queries confirmed the
June file contributes zero September pickups. Its pickup months contain 12
May records, 44,150 June records, and 1 July record. Both September reporting
tables sum to 46,650 trips. The September dashboard is unaffected by this
June load; a June chart would use a different pickup-date filter.

## Final wrap-up

- [x] Record the new-month load, repeat behavior, and warning interpretation.
- [x] Update the root README and ingestion guide to reflect the implemented automation.
- [x] Verify the June load's impact on the current Metabase dashboard. All four saved charts use September pickup-date filters, and the June file contributes zero September pickups. The existing screenshots remain September examples.
- [x] Prepare and review the final verification documentation and Metabase Compose rename, including updated commands and CI references.

No additional infrastructure is required to finish this scope. Airflow remains
local and manually triggered; CI validates code without connecting to Snowflake.
Automatic scheduling, hosted deployment, and a permanent ingestion ledger are
possible later extensions.

## Portfolio documentation follow-up

- [x] Add a dashboard exposure linking Metabase to both reporting models. A fresh
  parse confirms that the exposure directly references both reporting models.
  Its lineage includes all six project models and both TLC raw sources,
  `green_trips` and `taxi_zones`. Documentation generation with an empty
  catalog also passed using the placeholder profile, without connecting to
  Snowflake.
- [x] Document how to inspect and view the exposure's lineage locally.

The exposure is descriptive metadata. It does not change transformations,
test results, or the live Metabase dashboard. README presentation improvements
are merged in PR #18. The exposure is merged in PR #19.

## Agreed future dbt improvements

Scope agreed on 2026-12-07 after reviewing the external recommendations.
Implement one bounded change at a time, explain it, and review its results
together before proceeding.

### 1. Dashboard exposure

- [x] Walk through `models/exposures.yml` and verify its two reporting-model dependencies in the dbt manifest.
- [x] Commit, push, and merge the exposure branch.
- [ ] Walk through the lineage visually in dbt Docs as a learning exercise.

Done when the user can trace a dashboard chart back to its reporting model
and upstream fact, staging models, and sources.

### 2. Add explicit duration quality flags

- [ ] Define separate treatments for missing timestamps and drop-off before pickup. Keep the original timestamps and every source record.
- [ ] Expose the agreed flags at trip grain and document their meanings and null behavior. Use specific names instead of a broad `is_anomaly` label.
- [ ] Keep reporting duration eligibility consistent with those flags. Long durations remain review candidates unless a justified business rule is agreed.
- [ ] Add focused unit tests for normal, zero, negative, and missing durations. Refresh existing incremental fact records deliberately if new columns are added there.
- [ ] Verify reconciliation and unchanged trip keys/counts, and confirm the three known June records are still visible.

Done when consumers can distinguish invalid and missing durations, and the
report's eligible duration count still follows the documented rule.

### 3. Learn and apply model contracts

- [ ] Start with `dim_zones`, then consider the stable reporting tables. Declare all output columns and verified Snowflake data types.
- [ ] Show that an intentional output name or type mismatch fails a build in an isolated test environment, then restore the valid model.
- [ ] Keep uniqueness, relationship, and reconciliation tests. Contracts enforce output structure and do not replace data quality tests.
- [ ] Evaluate the larger incremental fact separately, including compatible `on_schema_change` behavior, before adding its contract.

Done when the user understands the contract failure and the valid model builds
successfully with its existing tests.

### 4. Add SQLFluff to the existing CI workflow

- [ ] Choose a small, documented set of Snowflake SQL formatting and lint rules and pin compatible development dependencies.
- [ ] Verify the templating approach works with this project's macros and the credential-free CI profile. The dbt templater can require database access for some compile-time macros; do not add Snowflake secrets simply to enable linting.
- [ ] Format and review the affected SQL, preserving model names, grain, joins, and calculations.
- [ ] Add the lint command to the existing pull request workflow and verify both local linting and a GitHub-hosted run.

Done when a real formatting violation fails CI and the corrected SQL passes,
with the existing validation checks still running.

### 5. Add a Snowflake semantic view and Cortex Analyst use case

Roadmap only, agreed on 2026-12-07. Begin after the preceding walkthroughs
and dbt improvements. This feature has not been implemented or enabled.

**Use case:** Ask natural-language questions about recorded Green Taxi pickup
activity, inspect the generated SQL, and compare its answer with our tested
reporting queries. Start in Snowsight's Cortex Analyst interface.

- [ ] Confirm account/region availability, required privileges, and expected Cortex and warehouse costs before enabling the feature. Use a role scoped to the reporting data needed for the demo.
- [ ] Define one Snowflake semantic view, provisionally `NYC_TAXI.DEV.SV_GREEN_TAXI_PICKUP_ACTIVITY`, over `rpt_green_taxi_pickup_activity`. Its logical table retains the report's pickup date, hour, and original pickup location ID grain.
- [ ] Document date, hour, location ID/name, and borough dimensions. Explain that month means pickup month, zone names can repeat across IDs, unknown locations remain represented, and recorded pickups do not measure unmet demand.
- [ ] Define trip count as `sum(trip_count)`, reported fare as `sum(total_fare_amount)`, average fare as `sum(total_fare_amount) / nullif(sum(fare_count), 0)`, and average duration in minutes as `sum(total_duration_seconds) / nullif(sum(duration_count), 0) / 60`. Preserve signed fare treatment and duration eligibility; do not average precomputed averages.
- [ ] Add at least five reviewed question/SQL examples, using the semantic view's supported verified-query format. Cover a monthly total, top zones with IDs, an hourly comparison, a borough average fare, and an average duration aggregated across multiple days.
- [ ] Compare generated SQL and executed results with reference reporting queries at the same filters and grain. Verify at least one paraphrased question and one ambiguous or unsupported request; inspect clarification behavior rather than accepting an invented metric or date range.
- [ ] Store the semantic definition, setup commands, example questions, expected answers, evaluation results, and cleanup instructions in the repository. Explain how to re-create or validate the view after changes to the upstream report.

Example questions:

- Which ten pickup zones recorded the most trips in September 2026?
- How many pickups occurred at East Harlem North, location ID 74, at hour 8 in September 2026?
- What was the average reported fare by pickup borough in June 2026?
- What was the average eligible trip duration by borough across June and July 2026?

Done when reviewed questions produce correct results against the reference
SQL, the user can explain the metrics and inspect the generated SQL, and
the access, cost, and unsupported-question limitations are documented.

Use Snowflake semantic views for this Cortex Analyst integration. A dbt
exposure documents downstream dependencies; it does not define these AI
business semantics. Adding dbt's separate Semantic Layer/MetricFlow is not
a prerequisite for this scope. Start with one aggregate report so the demo
does not introduce a join between the two reporting tables and multiply counts.
A custom chatbot, Cortex Agent, Cortex Search, and Metabase integration are
outside the initial use case.

References: [Cortex Analyst](https://docs.snowflake.com/en/user-guide/snowflake-cortex/cortex-analyst),
[semantic views](https://docs.snowflake.com/en/user-guide/views-semantic/semantic-view-yaml-spec),
and [verified queries](https://docs.snowflake.com/en/user-guide/views-semantic/verified-query-repository).

### Conditional ideas and excluded rewrites

- Add an intermediate model when repeated or complex transformations justify it; the folder itself is not a requirement.
- Consider unknown dimension members only with a defined BI need. Preserve original source IDs, handle non-null unmatched IDs explicitly, and retain TLC's existing special IDs 264 and 265. The current relationship tests already fail on unmatched non-null IDs.
- Defer `dim_date`, zone snapshots, and extra testing/observability packages until there is a concrete calendar, changing-source, or monitoring requirement.
- Keep the current `stg_`, `fct_`, `dim_`, and `rpt_` names; do not rename models solely to imitate another convention. YAML is already split by layer.
- Keep the source filename/row-number identity and immutable-file correction procedure. Do not replace it with a hash of mutable trip attributes or a three-day pickup-date cutoff; those changes can collapse source records or miss historical backfills.
- Add clustering only after measured query behavior justifies it. Do not enforce blanket non-negative fare rules or quarantine trips solely because of an arbitrary duration threshold.

# Pull request checks

[Validate project](../.github/workflows/ci.yml) runs when a pull request targets
`main`. It can also be started manually from GitHub's Actions tab.

## What each check catches

| Check | What a failure means |
| --- | --- |
| `uv sync --locked` | Dependencies cannot install, or `uv.lock` disagrees with `pyproject.toml` |
| Python compilation | The ingestion script or DAG contains Python syntax errors |
| `bash -n` | The environment helper contains shell syntax errors |
| Compose validation | A Compose configuration is structurally invalid or requires an unresolved variable |
| `dbt deps` | The declared dbt packages cannot be resolved or downloaded |
| `dbt parse --no-partial-parse` | dbt cannot parse the project, for example due to invalid YAML, Jinja, or missing model references |

Each pull request runs on a fresh GitHub-hosted Ubuntu runner. The workflow
installs Python from `.python-version` and project dependencies from `uv.lock`.
New commits to the same PR cancel an older in-progress validation run.

## Snowflake access

The workflow uses a [placeholder dbt profile](../.github/dbt/profiles.yml).
Its values are public dummy values for parsing only. It needs no repository
secrets, private key, `.env`, or Snowflake account access.

Parsing does not execute SQL or dbt data tests, so a successful check does not
prove that SQL runs in Snowflake or that data quality tests pass. Python
compilation also does not import the DAG into Airflow. Continue to verify
runtime behavior through the [Airflow workflow](airflow/README.md) and its
dbt build. This CI workflow does not deploy or trigger Airflow.

## Reproduce the main checks locally

From the repository root:

```sh
uv sync --locked
uv run --locked python -m compileall -q scripts airflow/dags
bash -n scripts/load_env.sh
uv run --locked dbt deps --project-dir nyc_taxi_analytics --profiles-dir .github/dbt
uv run --locked dbt parse --no-partial-parse --project-dir nyc_taxi_analytics --profiles-dir .github/dbt
```

The commands explicitly select the placeholder profile; no `.env` load is
needed. Compose validation additionally uses the dummy environment variables
shown in the workflow file.

## Review a pull request result

Open the PR's **Checks** tab and select **Python, Compose, and dbt checks**.
If it fails, open the failed step's log, fix the issue, and push the correction.
The workflow runs again on that PR.

Adding the workflow does not automatically block merges. Requiring a passing
check is a separate GitHub branch protection or ruleset setting.

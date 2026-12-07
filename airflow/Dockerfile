FROM ghcr.io/astral-sh/uv:0.9.16 AS uv
FROM apache/airflow:3.3.1-python3.13

COPY --from=uv /uv /usr/local/bin/uv

USER root
# A new named volume inherits this directory's ownership on its first mount.
RUN mkdir -p /opt/taxi/data && chown airflow:0 /opt/taxi /opt/taxi/data
USER airflow
WORKDIR /opt/taxi

# Install the locked project dependencies separately from Airflow's packages.
COPY --chown=airflow:0 pyproject.toml uv.lock README.md ./
RUN UV_PYTHON_DOWNLOADS=never uv sync --locked --no-dev --no-install-project

COPY --chown=airflow:0 scripts/ingest_green_trips.py scripts/ingest_green_trips.py
COPY --chown=airflow:0 nyc_taxi_analytics/ nyc_taxi_analytics/
# Use the credential-free template with environment variables at runtime.
COPY --chown=airflow:0 nyc_taxi_analytics/profiles.yml.example profiles/profiles.yml

WORKDIR /opt/airflow

# AirSense — End-to-End AQI Data Engineering Pipeline

An automated ETL pipeline that extracts live air quality data for 18 major Indian
cities, transforms it with PySpark (AQI categorization, data quality flagging),
loads it into a PostgreSQL star schema, and visualizes it through a custom Streamlit
dashboard.

## Architecture

```
WAQI API ──extract──> raw JSON ──transform (PySpark)──> Parquet ──load──> PostgreSQL ──> Streamlit dashboard
                                                                              ^
                                                                    Windows Task Scheduler
                                                                    (hourly trigger)
```

## 1. Setup

```bash
# clone / unzip the project, then:
python -m venv venv
venv\Scripts\activate          # Windows
pip install -r requirements.txt
```

Get a free WAQI API token (instant, no card required):
https://aqicn.org/data-platform/token/

Set environment variables (Windows, permanent):
```bash
setx WAQI_TOKEN "80c59871dc1a6ac0b4374e16bf10510c4b054afa"
setx AQI_DB_PASSWORD "ROOT"
```
Close and reopen your terminal after `setx` for it to take effect.

## 2. Database setup

```bash
createdb -U postgres aqi_pipeline
psql -U postgres -d aqi_pipeline -f sql/schema.sql
```

## 3. Manual run (do this first to verify everything works)

```bash
python run_pipeline.py
```

Check `logs/pipeline.log` for output. You should see Extract -> Transform -> Load
all complete successfully. Run it 3-4 times over a few hours so the dashboard trend
chart has something to show.

## 4. Launch the dashboard

```bash
streamlit run dashboard/app.py
```

## 5. Automate with Windows Task Scheduler

1. Open Task Scheduler -> Create Task
2. General tab: name it `AQI Pipeline`, check "Run whether user is logged on or not"
3. Triggers tab: New -> Daily, recur every 1 day, repeat task every 1 hour for a duration of 1 day
4. Actions tab: New -> Action "Start a program" -> Program/script: browse to `run_pipeline.bat` in this project folder
5. Conditions/Settings: uncheck "Start the task only if the computer is on AC power" if running on a laptop

Verify it's working by checking `logs/pipeline.log` after the next scheduled run.

## Project structure

```
aqi-pipeline/
├── config/          # cities list, DB/API settings (env-var driven)
├── extract/          # WAQI API extraction with retry logic
├── transform/         # PySpark transform: flattening, AQI categorization, DQ flags
├── load/              # PostgreSQL upsert logic
├── sql/                # schema.sql (dim_city, fact_aqi_reading)
├── dashboard/          # Streamlit app
├── data/raw/            # raw JSON dumps (immutable, one per extraction run)
├── data/processed/       # cleaned Parquet output
├── logs/                  # pipeline/extract/load logs
├── run_pipeline.py         # orchestrator
└── run_pipeline.bat         # Task Scheduler entry point
```

## Design notes / talking points for interviews

- **Raw data is kept immutable** in `data/raw/` as JSON — if transform logic changes
  later, historical data can be reprocessed without re-hitting the API.
- **Star schema**: `dim_city` + `fact_aqi_reading`, with a unique constraint on
  `(city_id, extracted_at)` to make loads idempotent — rerunning the pipeline never
  creates duplicate rows.
- **Data quality flagging**: stations don't always report every pollutant; rows with
  more than 2 missing pollutant readings are flagged via `is_data_quality_flag`
  rather than silently dropped.
- **Retry logic with backoff** on the extract stage handles WAQI's free-tier rate
  limits and transient network failures.
- **Idempotent loads** via `ON CONFLICT DO NOTHING` mean the pipeline is safe to
  re-run manually without corrupting data, which matters once it's also running on
  a schedule.

## Known limitations / next steps

- WAQI free tier has a request-rate limit — the 1-second delay between city calls
  in `extract.py` respects that, but very frequent scheduling could still hit limits.
- Currently single-machine local Postgres; could be swapped for a cloud Postgres
  instance (e.g. Supabase free tier) with no code changes beyond `config/settings.py`.
- No alerting yet — a natural next step would be a Slack/email webhook when AQI
  crosses into "Unhealthy" for a watched city.

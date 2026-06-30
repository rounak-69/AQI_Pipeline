"""
LOAD STAGE
Reads the processed Parquet output from the transform stage and loads it into
PostgreSQL (dim_city + fact_aqi_reading), upserting cities and skipping duplicate
readings (same city + same extraction timestamp).

Run standalone:
    python load/load.py data/processed/aqi_raw_20260630_103000_processed.parquet
"""

import sys
import os
import glob
import logging

sys.path.append(os.path.join(os.path.dirname(__file__), ".."))
from config.settings import DB_CONFIG, LOG_DIR

import pandas as pd
import psycopg2
from psycopg2.extras import execute_values

os.makedirs(LOG_DIR, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    handlers=[
        logging.FileHandler(os.path.join(LOG_DIR, "load.log")),
        logging.StreamHandler(sys.stdout),
    ],
)
logger = logging.getLogger("load")


def get_connection():
    return psycopg2.connect(**DB_CONFIG)


def upsert_cities(conn, df: pd.DataFrame) -> dict:
    """Ensure every city in this batch exists in dim_city, return {waqi_id: city_id}."""
    cities = df[["city", "state", "waqi_id"]].drop_duplicates()

    with conn.cursor() as cur:
        for _, row in cities.iterrows():
            cur.execute(
                """
                INSERT INTO dim_city (city_name, state_name, waqi_id)
                VALUES (%s, %s, %s)
                ON CONFLICT (waqi_id) DO NOTHING
                """,
                (row["city"], row["state"], row["waqi_id"]),
            )
        conn.commit()

        cur.execute("SELECT city_id, waqi_id FROM dim_city")
        return {waqi_id: city_id for city_id, waqi_id in cur.fetchall()}


def load_fact_readings(conn, df: pd.DataFrame, city_id_map: dict) -> tuple[int, int]:
    df = df.copy()
    df["city_id"] = df["waqi_id"].map(city_id_map)
    df = df.dropna(subset=["city_id"])

    cols = [
        "city_id", "extracted_at", "station_reading_time", "overall_aqi",
        "aqi_category", "pm25", "pm10", "no2", "so2", "co", "o3",
        "missing_pollutant_count", "dominant_pollutant",
        "is_data_quality_flag", "ingestion_date",
    ]
    records = [tuple(r) for r in df[cols].itertuples(index=False, name=None)]

    insert_sql = f"""
        INSERT INTO fact_aqi_reading ({", ".join(cols)})
        VALUES %s
        ON CONFLICT (city_id, extracted_at) DO NOTHING
    """

    with conn.cursor() as cur:
        before = _row_count(cur)
        execute_values(cur, insert_sql, records)
        conn.commit()
        after = _row_count(cur)

    return len(records), after - before


def _row_count(cur) -> int:
    cur.execute("SELECT COUNT(*) FROM fact_aqi_reading")
    return cur.fetchone()[0]


def run_load(parquet_path: str):
    df = pd.read_parquet(parquet_path)
    if df.empty:
        logger.warning(f"{parquet_path} has no rows, nothing to load")
        return

    conn = get_connection()
    try:
        city_id_map = upsert_cities(conn, df)
        attempted, inserted = load_fact_readings(conn, df, city_id_map)
        logger.info(
            f"Load complete: {attempted} rows attempted, {inserted} new rows inserted "
            f"({attempted - inserted} duplicates skipped)"
        )
    finally:
        conn.close()


if __name__ == "__main__":
    if len(sys.argv) > 1:
        path = sys.argv[1]
    else:
        files = sorted(glob.glob("data/processed/*_processed.parquet"))
        if not files:
            print("No processed files found. Run transform.py first.")
            sys.exit(1)
        path = files[-1]

    run_load(path)

"""
EXTRACT STAGE
Pulls current AQI + pollutant readings for every city in config/cities.py
from the WAQI public API and dumps raw JSON to data/raw/ with a timestamp.

Run standalone:
    python extract/extract.py

This is intentionally "dumb" - it does not transform or validate data, it just
captures the raw API response as-is. That's a deliberate ETL design choice:
keep raw data immutable so you can always re-process it if your transform logic changes.
"""

import sys
import os
import json
import time
import logging
from datetime import datetime, timezone

sys.path.append(os.path.join(os.path.dirname(__file__), ".."))
from config.settings import WAQI_TOKEN, WAQI_BASE_URL, RAW_DATA_DIR, LOG_DIR
from config.cities import CITIES

import requests

os.makedirs(LOG_DIR, exist_ok=True)
os.makedirs(RAW_DATA_DIR, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    handlers=[
        logging.FileHandler(os.path.join(LOG_DIR, "extract.log")),
        logging.StreamHandler(sys.stdout),
    ],
)
logger = logging.getLogger("extract")


def fetch_city_aqi(city_slug: str, retries: int = 3, backoff: int = 5) -> dict | None:
    """Fetch one city's reading. Retries on transient failures, returns None on hard failure."""
    url = f"{WAQI_BASE_URL}/{city_slug}/?token={WAQI_TOKEN}"

    for attempt in range(1, retries + 1):
        try:
            resp = requests.get(url, timeout=10)
            resp.raise_for_status()
            payload = resp.json()

            if payload.get("status") != "ok":
                logger.warning(f"{city_slug}: API returned status={payload.get('status')}")
                return None

            return payload

        except requests.exceptions.RequestException as e:
            logger.warning(f"{city_slug}: attempt {attempt}/{retries} failed - {e}")
            if attempt < retries:
                time.sleep(backoff)

    logger.error(f"{city_slug}: all {retries} attempts failed, skipping")
    return None


def run_extract() -> str:
    if not WAQI_TOKEN:
        logger.error("WAQI_TOKEN is not set. Get a free token at https://aqicn.org/data-platform/token/")
        sys.exit(1)

    run_ts = datetime.now(timezone.utc)
    batch = []
    success_count, fail_count = 0, 0

    for entry in CITIES:
        data = fetch_city_aqi(entry["waqi_id"])
        if data is None:
            fail_count += 1
            continue

        batch.append({
            "city": entry["city"],
            "state": entry["state"],
            "waqi_id": entry["waqi_id"],
            "extracted_at": run_ts.isoformat(),
            "raw_response": data,
        })
        success_count += 1
        time.sleep(1)  # be polite to the free-tier API

    out_path = os.path.join(
        RAW_DATA_DIR, f"aqi_raw_{run_ts.strftime('%Y%m%d_%H%M%S')}.json"
    )
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(batch, f, ensure_ascii=False, indent=2)

    logger.info(f"Extract complete: {success_count} succeeded, {fail_count} failed -> {out_path}")
    return out_path


if __name__ == "__main__":
    run_extract()

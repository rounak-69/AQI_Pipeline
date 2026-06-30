"""
Central config. Loads sensitive values from environment variables so the API token
and DB password never get hardcoded or committed to git.

Before running anything, set these in your shell (or create a .env and use python-dotenv):

    setx WAQI_TOKEN "your_token_here"          (Windows, permanent)
    set WAQI_TOKEN=your_token_here             (Windows, current session)
    export WAQI_TOKEN=your_token_here          (Mac/Linux)

Get a free token (instant, no card) at: https://aqicn.org/data-platform/token/
"""

import os
from dotenv import load_dotenv

load_dotenv()

# --- WAQI API ---
WAQI_TOKEN = os.environ.get("WAQI_TOKEN", "")
WAQI_BASE_URL = "https://api.waqi.info/feed"

# --- PostgreSQL ---
DB_CONFIG = {
    "host": os.environ.get("AQI_DB_HOST", "localhost"),
    "port": os.environ.get("AQI_DB_PORT", "5432"),
    "dbname": os.environ.get("AQI_DB_NAME", "aqi_pipeline"),
    "user": os.environ.get("AQI_DB_USER", "postgres"),
    "password": os.environ.get("AQI_DB_PASSWORD", ""),
}

# --- Paths ---
RAW_DATA_DIR = "data/raw"
PROCESSED_DATA_DIR = "data/processed"
LOG_DIR = "logs"

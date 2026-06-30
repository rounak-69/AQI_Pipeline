"""
TRANSFORM STAGE (PySpark)

Reads raw JSON dumps from data/raw/, flattens the nested WAQI response into a clean
tabular schema, computes the AQI health category, and flags records with missing
pollutant sensors (a real-world data quality issue - not every station reports every
pollutant every hour).

Run standalone:
    python transform/transform.py data/raw/aqi_raw_20260630_103000.json

Or import run_transform() and call it from the orchestrator with a specific file path.
"""

import sys
import os
import glob
import pandas as pd

os.environ["HADOOP_HOME"] = r"C:\hadoop"
os.environ["hadoop.home.dir"] = r"C:\hadoop"

print("HADOOP_HOME =", os.environ.get("HADOOP_HOME"))
print("PATH contains hadoop =", r"C:\hadoop\bin" in os.environ.get("PATH", ""))

sys.path.append(os.path.join(os.path.dirname(__file__), ".."))
from config.settings import PROCESSED_DATA_DIR

from pyspark.sql import SparkSession, functions as F
from pyspark.sql.types import (
    StructType, StructField, StringType, DoubleType, TimestampType, IntegerType
)

POLLUTANT_KEYS = ["pm25", "pm10", "no2", "so2", "co", "o3"]

# WAQI uses the US EPA 0-500 AQI scale for its aggregate index
AQI_BREAKPOINTS = [
    (0, 50, "Good"),
    (51, 100, "Moderate"),
    (101, 150, "Unhealthy for Sensitive Groups"),
    (151, 200, "Unhealthy"),
    (201, 300, "Very Unhealthy"),
    (301, 500, "Hazardous"),
]


def categorize_aqi(aqi_value):
    if aqi_value is None:
        return "Unknown"
    for low, high, label in AQI_BREAKPOINTS:
        if low <= aqi_value <= high:
            return label
    return "Hazardous" if aqi_value > 500 else "Unknown"


def get_spark_session():
    return (
        # SparkSession.builder
        # .appName("AQI-Transform")
        # .config("spark.sql.shuffle.partitions", "4")  # small local dataset, no need for 200
        # .master("local[*]")
        # .getOrCreate()
        SparkSession.builder
        .appName("AQI-Transform")
        .master("local[*]")
        .config("spark.sql.shuffle.partitions", "4")
        .config("spark.hadoop.io.native.lib.available", "false")
        .config("spark.hadoop.fs.file.impl", "org.apache.hadoop.fs.LocalFileSystem")
        .getOrCreate()
    )


def flatten_record(record: dict) -> dict:
    """Pull the fields we care about out of one raw WAQI API response."""
    raw = record.get("raw_response", {}).get("data", {})

    iaqi = raw.get("iaqi", {})
    pollutants = {}
    for key in POLLUTANT_KEYS:
        value = iaqi.get(key, {}).get("v")

        try:
            pollutants[key] = float(value) if value is not None else None
        except (TypeError, ValueError):
            pollutants[key] = None
    missing_count = sum(1 for v in pollutants.values() if v is None)

    overall_aqi = raw.get("aqi")
    # WAQI returns "-" for stations with no current reading
    if overall_aqi == "-" or overall_aqi is None:
        overall_aqi = None
    else:
        try:
            overall_aqi = int(overall_aqi)
        except (ValueError, TypeError):
            overall_aqi = None

    reading_time = raw.get("time", {}).get("s")  # "YYYY-MM-DD HH:MM:SS" local station time

    return {
        "city": record.get("city"),
        "state": record.get("state"),
        "waqi_id": record.get("waqi_id"),
        "extracted_at": record.get("extracted_at"),
        "station_reading_time": reading_time,
        "overall_aqi": overall_aqi,
        "aqi_category": categorize_aqi(overall_aqi),
        "pm25": pollutants["pm25"],
        "pm10": pollutants["pm10"],
        "no2": pollutants["no2"],
        "so2": pollutants["so2"],
        "co": pollutants["co"],
        "o3": pollutants["o3"],
        "missing_pollutant_count": missing_count,
        "dominant_pollutant": raw.get("dominentpol"),
    }


def run_transform(raw_json_path: str) -> str:
    import json

    with open(raw_json_path, "r", encoding="utf-8") as f:
        raw_batch = json.load(f)

    flattened = [flatten_record(r) for r in raw_batch]

    spark = get_spark_session()

    schema = StructType([
        StructField("city", StringType(), True),
        StructField("state", StringType(), True),
        StructField("waqi_id", StringType(), True),
        StructField("extracted_at", StringType(), True),
        StructField("station_reading_time", StringType(), True),
        StructField("overall_aqi", IntegerType(), True),
        StructField("aqi_category", StringType(), True),
        StructField("pm25", DoubleType(), True),
        StructField("pm10", DoubleType(), True),
        StructField("no2", DoubleType(), True),
        StructField("so2", DoubleType(), True),
        StructField("co", DoubleType(), True),
        StructField("o3", DoubleType(), True),
        StructField("missing_pollutant_count", IntegerType(), True),
        StructField("dominant_pollutant", StringType(), True),
    ])

    df = spark.createDataFrame(flattened, schema=schema)

    # cast timestamp-ish strings properly
    df = (
        df
        .withColumn("extracted_at", F.to_timestamp("extracted_at"))
        .withColumn("station_reading_time", F.to_timestamp("station_reading_time"))
        .withColumn("is_data_quality_flag", F.col("missing_pollutant_count") > 2)
        .withColumn("ingestion_date", F.to_date("extracted_at"))
    )

    # drop records where we couldn't even get an overall AQI - genuinely unusable rows
    df = df.filter(F.col("overall_aqi").isNotNull())

    os.makedirs(PROCESSED_DATA_DIR, exist_ok=True)
    base = os.path.splitext(os.path.basename(raw_json_path))[0]
    out_path = os.path.join(PROCESSED_DATA_DIR, f"{base}_processed.parquet")

    # df.write.mode("overwrite").parquet(out_path)
    row_count = df.count()
    pdf = df.toPandas()

    pdf.to_parquet(
        out_path,
        engine="pyarrow",
        index=False
    )


    # row_count = df.count()
    print(f"Transform complete: {row_count} clean rows -> {out_path}")

    spark.stop()
    return out_path


if __name__ == "__main__":
    if len(sys.argv) > 1:
        path = sys.argv[1]
    else:
        # default to most recent raw file
        files = sorted(glob.glob("data/raw/aqi_raw_*.json"))
        if not files:
            print("No raw files found in data/raw/. Run extract.py first.")
            sys.exit(1)
        path = files[-1]

    run_transform(path)

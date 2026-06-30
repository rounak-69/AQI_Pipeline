"""
PIPELINE ORCHESTRATOR
Runs Extract -> Transform -> Load end to end. This is the single entry point
both for manual runs and for Windows Task Scheduler.

Manual run:
    python run_pipeline.py

Task Scheduler will call this via run_pipeline.bat (see project root).
"""

import sys
import os
import logging
from datetime import datetime


print("Python:", sys.executable)
print("User:", os.getlogin())
print("Temp:", os.environ.get("TEMP"))

sys.path.append(os.path.dirname(__file__))
from config.settings import LOG_DIR
from extract.extract import run_extract
from transform.transform import run_transform
from load.load import run_load

os.makedirs(LOG_DIR, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    handlers=[
        logging.FileHandler(os.path.join(LOG_DIR, "pipeline.log")),
        logging.StreamHandler(sys.stdout),
    ],
)
logger = logging.getLogger("pipeline")


def main():
    start = datetime.now()
    logger.info("=" * 60)
    logger.info("Pipeline run started")

    try:
        raw_path = run_extract()
        logger.info(f"[1/3] Extract OK -> {raw_path}")

        processed_path = run_transform(raw_path)
        logger.info(f"[2/3] Transform OK -> {processed_path}")

        run_load(processed_path)
        logger.info("[3/3] Load OK")

        elapsed = (datetime.now() - start).total_seconds()
        logger.info(f"Pipeline run completed successfully in {elapsed:.1f}s")

    except Exception:
        logger.exception("Pipeline run FAILED")
        sys.exit(1)


if __name__ == "__main__":
    main()

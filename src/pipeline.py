
import os
import sys
import csv
import time
import logging
import subprocess
import tempfile

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():

    # Create the required folders

    for folder in [

        "data/interim",
        "data/rejected",
        "data/final",
        "reports/figures",
        "logs",
        "notebooks"

    ]:

        (ROOT / folder).mkdir(
            parents=True,
            exist_ok=True
        )

    # Configure complete pipeline logging

    logging.Formatter.converter = time.gmtime

    logging.basicConfig(

        level=logging.INFO,

        format="%(asctime)s UTC | %(levelname)s | %(message)s",

        handlers=[

            logging.FileHandler(
                ROOT / "logs/pipeline.log",
                encoding="utf-8"
            ),

            logging.StreamHandler(sys.stdout)
        ],

        force=True
    )

    logger = logging.getLogger("pipeline")

    logger.info("OFFLINE PIPELINE STARTED")

    # Verify required raw snapshots exist

    manifest_path = ROOT / "data/raw/MANIFEST.csv"

    with open(
        manifest_path,
        newline="",
        encoding="utf-8"
    ) as f:

        manifest = list(csv.DictReader(f))

    sources = {
        record["source"]
        for record in manifest
    }

    required_sources = {

        "air_quality",

        "historical_weather",

        "airport_metar",

        "station_metadata",

        "station_robots_canonical"
    }

    assert required_sources.issubset(sources), \
        "Required raw snapshots are missing."

    stages = [

        "profiling.py",

        "scraping.py",

        "cleaning.py",

        "transformation.py",

        "integration.py",

        "validation.py",

        "visualization.py",

        "publishing.py",

        "traceability.py"
    ]

    # Prevent network connections in the offline pipeline

    with tempfile.TemporaryDirectory() as guard_dir:

        guard = Path(guard_dir) / "sitecustomize.py"

        guard.write_text(

            """
import socket

def blocked(*args, **kwargs):
    raise RuntimeError("Network disabled: offline pipeline")

socket.create_connection = blocked
socket.getaddrinfo = blocked
socket.socket.connect = blocked
socket.socket.connect_ex = blocked
""",

            encoding="utf-8"
        )

        env = os.environ.copy()

        env["PYTHONPATH"] = (
            guard_dir
            + os.pathsep
            + env.get("PYTHONPATH", "")
        )

        # Confirm that the network guard was loaded

        subprocess.run(

            [
                sys.executable,
                "-c",
                "import socket; assert socket.create_connection.__name__ == 'blocked'"
            ],

            env=env,

            check=True
        )

        logger.info("Network access disabled.")

        for stage in stages:

            started = time.monotonic()

            logger.info("START: %s", stage)

            process = subprocess.Popen(

                [
                    sys.executable,
                    "-u",
                    str(ROOT / "src" / stage)
                ],

                cwd=ROOT,

                env=env,

                stdout=subprocess.PIPE,

                stderr=subprocess.STDOUT,

                text=True,

                encoding="utf-8",

                errors="replace"
            )

            for line in process.stdout:

                logger.info("%s", line.rstrip())

            result = process.wait()

            if result != 0:

                logger.error("FAILED: %s", stage)

                raise RuntimeError(
                    f"Pipeline failed at {stage}"
                )

            logger.info(
                "PASS: %s | %.2f seconds",
                stage,
                time.monotonic() - started
            )

    logger.info("ALL PIPELINE STAGES COMPLETED SUCCESSFULLY")


if __name__ == "__main__":
    main()

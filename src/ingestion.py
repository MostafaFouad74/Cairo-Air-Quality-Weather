
import csv
import io
import json
import time
import hashlib
import logging
import requests
import pandas as pd
import yaml

from pathlib import Path
from datetime import datetime, timedelta, timezone


# ==================================================
# 1. Load Configuration
# ==================================================

ROOT = Path(__file__).resolve().parents[1]

with open(ROOT / "config.yaml", encoding="utf-8") as f:
    CONFIG = yaml.safe_load(f)

RAW_DIR = ROOT / CONFIG["paths"]["raw"]
MANIFEST_PATH = RAW_DIR / "MANIFEST.csv"

RAW_DIR.mkdir(parents=True, exist_ok=True)

SETTINGS = CONFIG["api_settings"]

LAT = CONFIG["project"]["latitude"]
LON = CONFIG["project"]["longitude"]
STATION = CONFIG["project"]["station_id"]

START = datetime.strptime(
    CONFIG["date_range"]["start_date"], "%Y-%m-%d"
).date()

END = datetime.strptime(
    CONFIG["date_range"]["end_date"], "%Y-%m-%d"
).date()


# ==================================================
# 2. Logging
# ==================================================

log_formatter = logging.Formatter(
    "%(asctime)s UTC | %(levelname)s | %(message)s"
)

log_formatter.converter = time.gmtime

file_handler = logging.FileHandler(
    ROOT / "logs/pipeline.log",
    encoding="utf-8"
)

file_handler.setFormatter(log_formatter)

console_handler = logging.StreamHandler()
console_handler.setFormatter(log_formatter)

logger = logging.getLogger("ingestion")
logger.setLevel(logging.INFO)
logger.handlers.clear()
logger.addHandler(file_handler)
logger.addHandler(console_handler)


# ==================================================
# 3. API Requests with Retry and Timeout
# ==================================================

session = requests.Session()

session.headers.update({
    "User-Agent": "Cairo-Air-Quality-Academic-Project/1.0"
})


def fetch_data(url, params, allow_redirects=True):

    attempts = SETTINGS["max_attempts"]
    delay = SETTINGS["retry_delay_seconds"]

    for attempt in range(1, attempts + 1):

        try:

            response = session.get(
                url,
                params=params,
                timeout=SETTINGS["timeout_seconds"],
                allow_redirects=allow_redirects
            )

            response.raise_for_status()

            time.sleep(SETTINGS["request_delay_seconds"])

            return response

        except requests.exceptions.RequestException as error:

            logger.warning(
                "Attempt %s/%s failed: %s",
                attempt, attempts, error
            )

            status = (
                error.response.status_code
                if error.response is not None
                else None
            )

            # Do not retry permanent client errors
            if status is not None:

                if 400 <= status < 500 and status != 429:
                    raise

            if attempt == attempts:

                logger.error("Maximum attempts reached.")
                raise

            wait = delay * (2 ** (attempt - 1))

            if error.response is not None:

                retry_after = error.response.headers.get(
                    "Retry-After", ""
                )

                if retry_after.isdigit():
                    wait = max(wait, int(retry_after))

            logger.info("Retrying in %s seconds.", wait)

            time.sleep(wait)


# ==================================================
# 4. Create Date Windows
# ==================================================

def date_windows(start, end, chunk_days):

    current = start

    while current <= end:

        window_end = min(
            current + timedelta(days=chunk_days - 1),
            end
        )

        yield current, window_end

        current = window_end + timedelta(days=1)


# ==================================================
# 5. Manifest Management
# ==================================================

MANIFEST_COLUMNS = [
    "file",
    "source_url",
    "retrieved_at_utc",
    "sha256",
    "rows",
    "notes",
    "source",
    "window_start",
    "window_end"
]


def load_manifest():

    if not MANIFEST_PATH.exists():
        return []

    with open(
        MANIFEST_PATH,
        newline="",
        encoding="utf-8"
    ) as f:

        return list(csv.DictReader(f))


manifest = load_manifest()


def save_manifest():

    temporary_path = MANIFEST_PATH.with_suffix(".tmp")

    with open(
        temporary_path,
        "w",
        newline="",
        encoding="utf-8"
    ) as f:

        writer = csv.DictWriter(
            f,
            fieldnames=MANIFEST_COLUMNS
        )

        writer.writeheader()
        writer.writerows(manifest)

    temporary_path.replace(MANIFEST_PATH)


def calculate_sha256(content):

    return hashlib.sha256(content).hexdigest()


# ==================================================
# 6. Check Existing Raw Files
# ==================================================

def already_downloaded(source, start, end):

    for record in manifest:

        if (
            record["source"] == source
            and record["window_start"] == str(start)
            and record["window_end"] == str(end)
        ):

            path = ROOT / record["file"]

            if not path.exists():
                raise FileNotFoundError(
                    f"Missing raw file: {path}"
                )

            current_hash = calculate_sha256(
                path.read_bytes()
            )

            if current_hash != record["sha256"]:
                raise ValueError(
                    f"Raw file hash mismatch: {path}"
                )

            return True

    return False


# ==================================================
# 7. Save Original Raw Data
# ==================================================

def save_raw(response, source, start, end, extension, rows):

    retrieved = datetime.now(timezone.utc)

    timestamp = retrieved.strftime("%Y%m%dT%H%M%S%fZ")

    filename = (
        f"{source}_{start}_{end}_{timestamp}.{extension}"
    )

    path = RAW_DIR / filename

    content = response.content

    # Save exactly what the server returned
    with open(path, "xb") as f:
        f.write(content)

    manifest.append({

        "file": path.relative_to(ROOT).as_posix(),

        "source_url": response.url,

        "retrieved_at_utc": retrieved.isoformat(),

        "sha256": calculate_sha256(content),

        "rows": rows,

        "notes": "Original unmodified source response",

        "source": source,

        "window_start": str(start),

        "window_end": str(end)
    })

    save_manifest()

    logger.info(
        "Saved %s | Rows: %s",
        filename,
        rows
    )


# ==================================================
# 8. Download Open-Meteo Data
# ==================================================

def download_open_meteo(source, variables):

    url = CONFIG["sources"][source]

    for start, end in date_windows(
        START,
        END,
        SETTINGS["chunk_days"]
    ):

        if already_downloaded(source, start, end):

            logger.info(
                "Verified existing file: %s | %s to %s",
                source, start, end
            )

            continue

        params = {
            "latitude": LAT,
            "longitude": LON,
            "start_date": str(start),
            "end_date": str(end),
            "hourly": ",".join(variables),
            "timezone": "GMT"
        }

        if source == "air_quality":
            params["domains"] = "cams_global"

        response = fetch_data(url, params)

        data = response.json()

        if "hourly" not in data:
            raise ValueError(
                f"Unexpected API response: {data}"
            )

        hourly = data["hourly"]

        rows = len(hourly["time"])

        for variable in variables:

            if len(hourly[variable]) != rows:
                raise ValueError(
                    f"Array length mismatch: {variable}"
                )

        save_raw(
            response,
            source,
            start,
            end,
            "json",
            rows
        )


# ==================================================
# 9. Download Airport METAR Data
# ==================================================

def download_metar():

    source = "airport_metar"

    for start, end in date_windows(
        START,
        END,
        366
    ):

        if already_downloaded(source, start, end):

            logger.info(
                "Verified existing METAR: %s to %s",
                start, end
            )

            continue

        exclusive_end = end + timedelta(days=1)

        params = {

            "network": "EG__ASOS",
            "station": STATION,
            "data": "all",

            "year1": start.year,
            "month1": start.month,
            "day1": start.day,

            "year2": exclusive_end.year,
            "month2": exclusive_end.month,
            "day2": exclusive_end.day,

            "tz": "Etc/UTC",
            "format": "onlycomma",
            "missing": "M",
            "latlon": "yes",
            "report_type": [3, 4]
        }

        response = fetch_data(
            CONFIG["sources"][source],
            params
        )

        sample = pd.read_csv(
            io.StringIO(response.text),
            comment="#",
            dtype=str,
            keep_default_na=False
        )

        required = {"station", "valid", "metar"}

        if not required.issubset(sample.columns):

            raise ValueError(
                "Unexpected METAR response format."
            )

        save_raw(
            response,
            source,
            start,
            end,
            "csv",
            len(sample)
        )


# ==================================================
# 10. Run All Downloads
# ==================================================

def main():

    logger.info("Starting data ingestion.")

    download_open_meteo(
        "air_quality",
        ["pm2_5", "pm10"]
    )

    download_open_meteo(
        "historical_weather",
        [
            "temperature_2m",
            "relative_humidity_2m",
            "wind_speed_10m"
        ]
    )

    download_metar()

    logger.info("All primary sources downloaded.")

    summary = pd.DataFrame(manifest)

    summary["rows"] = pd.to_numeric(summary["rows"])

    print("\n========== INGESTION SUMMARY ==========")

    print(
        summary.groupby("source").agg(
            files=("file", "count"),
            total_rows=("rows", "sum")
        )
    )

    print("\nManifest saved to:", MANIFEST_PATH)


if __name__ == "__main__":
    main()

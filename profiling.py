
import json
import hashlib
import pandas as pd
import yaml

from pathlib import Path


# ==================================================
# 1. Configuration
# ==================================================

ROOT = Path(__file__).resolve().parents[1]

with open(ROOT / "config.yaml", encoding="utf-8") as f:
    CONFIG = yaml.safe_load(f)

RAW = ROOT / "data/raw"
INTERIM = ROOT / "data/interim"
REPORTS = ROOT / "reports"

MANIFEST = pd.read_csv(RAW / "MANIFEST.csv")


# ==================================================
# 2. Verify Raw File Integrity
# ==================================================

def verify_raw_files():

    for _, record in MANIFEST.iterrows():

        path = ROOT / record["file"]

        if not path.exists():
            raise FileNotFoundError(path)

        actual_hash = hashlib.sha256(
            path.read_bytes()
        ).hexdigest()

        if actual_hash != record["sha256"]:
            raise ValueError(
                f"Hash mismatch: {path.name}"
            )

    print(
        f"Verified {len(MANIFEST)} raw files successfully."
    )


# ==================================================
# 3. Parse API Parallel Arrays
# ==================================================

def load_api(source):

    frames = []

    records = MANIFEST[
        MANIFEST["source"] == source
    ].sort_values("window_start")

    for _, record in records.iterrows():

        with open(
            ROOT / record["file"],
            encoding="utf-8"
        ) as f:

            data = json.load(f)

        df = pd.DataFrame(data["hourly"])

        assert len(df) == int(record["rows"])

        df["station_id"] = CONFIG["project"]["station_id"]

        df["grid_latitude"] = data.get("latitude")

        df["grid_longitude"] = data.get("longitude")

        df["raw_file"] = record["file"]

        df["raw_row"] = range(1, len(df) + 1)

        frames.append(df)

    return pd.concat(frames, ignore_index=True)


# ==================================================
# 4. Parse METAR CSV Files
# ==================================================

def load_metar():

    frames = []

    records = MANIFEST[
        MANIFEST["source"] == "airport_metar"
    ].sort_values("window_start")

    for _, record in records.iterrows():

        df = pd.read_csv(
            ROOT / record["file"],
            comment="#",
            dtype=str,
            keep_default_na=False
        )

        assert len(df) == int(record["rows"])

        df["raw_file"] = record["file"]

        df["raw_row"] = range(1, len(df) + 1)

        frames.append(df)

    return pd.concat(frames, ignore_index=True)


# ==================================================
# 5. Identify Missing Values
# ==================================================

def missing_mask(series):

    return (
        series.isna()
        | series.astype("string")
        .str.strip()
        .isin(["", "M", "NaN", "None", "null"])
    )


# ==================================================
# 6. Column Profiling
# ==================================================

def profile_columns(df, source, numeric_columns):

    results = []

    for column in df.columns:

        if column in ["raw_file", "raw_row"]:
            continue

        missing = missing_mask(df[column])

        numeric = pd.to_numeric(
            df[column].mask(missing),
            errors="coerce"
        )

        results.append({

            "source": source,
            "column": column,
            "dtype": str(df[column].dtype),
            "total_rows": len(df),
            "missing_count": int(missing.sum()),
            "missing_percent": round(
                missing.mean() * 100, 4
            ),
            "unique_values": df[column]
            .mask(missing).nunique(),

            "numeric_min": (
                numeric.min()
                if column in numeric_columns
                else None
            ),

            "numeric_max": (
                numeric.max()
                if column in numeric_columns
                else None
            ),

            "numeric_mean": (
                numeric.mean()
                if column in numeric_columns
                else None
            ),

            "invalid_numeric_count": (
                int((numeric.isna() & ~missing).sum())
                if column in numeric_columns
                else None
            )
        })

    return pd.DataFrame(results)


# ==================================================
# 7. Dataset-Level Profiling
# ==================================================

def profile_dataset(df, source, key_columns):

    data_columns = [
        c for c in df.columns
        if c not in ["raw_file", "raw_row"]
    ]

    return {

        "source": source,

        "rows": len(df),

        "columns": len(data_columns),

        "exact_duplicate_rows": int(
            df.duplicated(
                subset=data_columns
            ).sum()
        ),

        "duplicate_keys": int(
            df.duplicated(
                subset=key_columns
            ).sum()
        ),

        "total_missing_values": int(
            sum(
                missing_mask(df[c]).sum()
                for c in data_columns
            )
        )
    }


# ==================================================
# 8. Execute Profiling
# ==================================================

def main():

    verify_raw_files()

    air = load_api("air_quality")

    weather = load_api("historical_weather")

    metar = load_metar()

    datasets = {

        "air_quality": air,

        "historical_weather": weather,

        "airport_metar": metar
    }

    numeric_columns = {

        "air_quality": [
            "pm2_5",
            "pm10",
            "grid_latitude",
            "grid_longitude"
        ],

        "historical_weather": [
            "temperature_2m",
            "relative_humidity_2m",
            "wind_speed_10m",
            "grid_latitude",
            "grid_longitude"
        ],

        "airport_metar": [
            "lat", "lon",
            "tmpf", "dwpf", "relh",
            "drct", "sknt", "p01i",
            "alti", "mslp", "vsby",
            "gust", "feel"
        ]
    }

    keys = {

        "air_quality": [
            "station_id", "time"
        ],

        "historical_weather": [
            "station_id", "time"
        ],

        "airport_metar": [
            "station", "valid"
        ]
    }

    profiles = []
    summaries = []

    for source, df in datasets.items():

        profiles.append(
            profile_columns(
                df,
                source,
                numeric_columns[source]
            )
        )

        summaries.append(
            profile_dataset(
                df,
                source,
                keys[source]
            )
        )

        df.to_csv(
            INTERIM / f"parsed_{source}.csv",
            index=False
        )

    column_report = pd.concat(
        profiles,
        ignore_index=True
    )

    summary = pd.DataFrame(summaries)

    column_report.to_csv(
        REPORTS / "raw_column_profile.csv",
        index=False
    )

    summary.to_csv(
        REPORTS / "raw_dataset_summary.csv",
        index=False
    )

    report = [
        "# Data Quality Report",
        "",
        "## Raw Data Integrity",
        f"All {len(MANIFEST)} manifest files verified.",
        "",
        "## Dataset Summary",
        "```",
        summary.to_string(index=False),
        "```",
        "",
        "## Missing Values and Numeric Ranges",
        "```",
        column_report.to_string(index=False),
        "```",
        "",
        "## Traceability",
        "Each parsed record retains its original raw file "
        "and one-based record position.",
        "",
        "## Cleaning Status",
        "No raw data was modified during profiling."
    ]

    (REPORTS / "data_quality_report.md").write_text(
        "\n".join(report),
        encoding="utf-8"
    )

    print("\n========== PROFILING SUMMARY ==========")

    print(summary.to_string(index=False))

    print("\nProfiling completed successfully.")


if __name__ == "__main__":
    main()


import pandas as pd
import numpy as np
import hashlib
import yaml

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"

with open(ROOT / "config.yaml", encoding="utf-8") as f:
    CONFIG = yaml.safe_load(f)


def main():

    df = pd.read_csv(
        ROOT / "data/interim/integrated_hourly.csv",
        low_memory=False
    )

    df["timestamp_utc"] = pd.to_datetime(
        df["timestamp_utc"],
        utc=True
    )

    manifest = pd.read_csv(
        ROOT / "data/raw/MANIFEST.csv"
    )

    results = []

    def check(name, failing_rows):

        results.append({

            "check": name,
            "passed": int(failing_rows) == 0,
            "failing_rows": int(failing_rows)
        })

    # 1. Raw file integrity

    invalid_hashes = 0

    for _, row in manifest.iterrows():

        path = ROOT / row["file"]

        if not path.exists():

            invalid_hashes += 1

        elif hashlib.sha256(
            path.read_bytes()
        ).hexdigest() != row["sha256"]:

            invalid_hashes += 1

    check("Raw SHA-256 integrity", invalid_hashes)

    # 2. Unique station-hour records

    check(
        "Unique station-hour keys",
        df.duplicated(
            ["station_id", "timestamp_utc"]
        ).sum()
    )

    # 3. Valid station

    check(
        "Valid station ID",
        (
            df["station_id"]
            != CONFIG["project"]["station_id"]
        ).sum()
    )

    # 4. Study period

    start = pd.Timestamp(
        CONFIG["date_range"]["start_date"],
        tz="UTC"
    )

    end = pd.Timestamp(
        CONFIG["date_range"]["end_date"],
        tz="UTC"
    ) + pd.Timedelta(days=1)

    check(
        "Timestamps inside study period",
        (
            (df["timestamp_utc"] < start)
            | (df["timestamp_utc"] >= end)
        ).sum()
    )

    # 5. Complete hourly timeline

    expected_hours = pd.date_range(
        start,
        end,
        freq="h",
        inclusive="left"
    )

    check(
        "Complete UTC hourly timeline",
        len(
            expected_hours.difference(
                df["timestamp_utc"]
            )
        )
    )

    # 6. Nonnegative pollutants

    check(
        "Nonnegative pollution values",
        (
            (df["pm2_5"] < 0)
            | (df["pm10"] < 0)
        ).sum()
    )

    # 7. Pollution range

    limits = CONFIG["cleaning"][
        "physical_screening"
    ]

    check(
        "Pollution screening limits",
        (
            (df["pm2_5"] > limits["pm2_5"][1])
            | (df["pm10"] > limits["pm10"][1])
        ).sum()
    )

    # 8. PM2.5 consistency

    check(
        "PM2.5 not greater than PM10",
        (df["pm2_5"] > df["pm10"]).sum()
    )

    # 9. Humidity range

    check(
        "Humidity between 0 and 100",
        (
            (df["relative_humidity_2m"] < 0)
            | (df["relative_humidity_2m"] > 100)
        ).sum()
    )

    # 10. Nonnegative wind speed

    check(
        "Nonnegative wind speed",
        (df["wind_speed_10m"] < 0).sum()
    )

    # 11. METAR matching tolerance

    check(
        "METAR difference within 30 minutes",
        (
            df["metar_time_diff_minutes"]
            > CONFIG["integration"][
                "metar_tolerance_minutes"
            ]
        ).sum()
    )

    # 12. Same station METAR matching

    matched = df["metar_timestamp_utc"].notna()

    check(
        "METAR matched to the same station",
        (
            matched
            & (
                df["metar_station_id"]
                != df["station_id"]
            )
        ).sum()
    )

    # 13. Verified coordinates of Cairo station

    correct_location = (

        np.isclose(
            df["station_latitude"],
            CONFIG["project"]["latitude"]
        )

        & np.isclose(
            df["station_longitude"],
            CONFIG["project"]["longitude"]
        )
    )

    check(
        "Verified Greater Cairo station coordinates",
        (~correct_location).sum()
    )

    # 14. Raw row reconciliation

    cleaning = pd.read_csv(
        REPORTS / "cleaning_summary.csv"
    )

    check(
        "Raw-clean-rejected row reconciliation",
        (
            cleaning["raw_rows"]
            != (
                cleaning["clean_rows"]
                + cleaning["rejected_rows"]
            )
        ).sum()
    )

    # 15. Final row provenance

    raw_counts = manifest.set_index(
        "file"
    )["rows"]

    invalid_lineage = pd.Series(
        False, index=df.index
    )

    for prefix in ["air", "weather", "metar"]:

        files = df[f"{prefix}_raw_file"]

        rows = df[f"{prefix}_raw_row"]

        max_rows = files.map(raw_counts)

        present = files.notna()

        invalid_lineage |= (

            present & (

                max_rows.isna()
                | rows.isna()
                | (rows < 1)
                | (rows > max_rows)
            )

        )

    # Air quality provenance must always exist
    invalid_lineage |= df["air_raw_file"].isna()

    check(
        "Valid final row provenance",
        invalid_lineage.sum()
    )

    # Export validation results

    results_df = pd.DataFrame(results)

    results_df.to_csv(
        REPORTS / "validation_results.csv",
        index=False
    )

    report = (
        "# Validation Report\n\n"
        "```\n"
        + results_df.to_string(index=False)
        + "\n```\n"
    )

    (REPORTS / "validation_report.md").write_text(
        report,
        encoding="utf-8"
    )

    print("\n========== VALIDATION RESULTS ==========")

    print(results_df.to_string(index=False))

    print(
        "\nPassed:",
        results_df["passed"].sum(),
        "/",
        len(results_df)
    )

    if not results_df["passed"].all():

        raise ValueError(
            "One or more validation checks failed."
        )

    print("\nValidation completed successfully!")


if __name__ == "__main__":
    main()

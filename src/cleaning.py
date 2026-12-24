
import json
import numpy as np
import pandas as pd
import yaml

from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]

with open(ROOT / "config.yaml", encoding="utf-8") as f:
    CONFIG = yaml.safe_load(f)

INTERIM = ROOT / "data/interim"
REJECTED = ROOT / "data/rejected"
REPORTS = ROOT / "reports"

LIMITS = CONFIG["cleaning"]["physical_screening"]

STATION = CONFIG["project"]["station_id"]

change_log = []
row_changes = []
rejected_rows = []
rejected_values = []
summaries = []


# ==================================================
# 1. Change Log
# ==================================================

def log_change(source, step, column, rule,
               affected, before="", after=""):

    change_log.append({

        "source": source,
        "step": step,
        "column": column,
        "rule": rule,
        "rows_affected": int(affected),
        "before_example": before,
        "after_example": after
    })


# ==================================================
# 2. Read Parsed Source
# ==================================================

def clean_source(source):

    raw = pd.read_csv(
        INTERIM / f"parsed_{source}.csv",
        dtype=str,
        keep_default_na=False
    )

    df = raw.copy()

    raw_count = len(df)

    missing_changes = {}

    def reject_rows(mask, reason):

        nonlocal df

        mask = mask.fillna(False)

        for idx in df.index[mask]:

            original = raw.loc[idx]

            rejected_rows.append({

                "source": source,
                "raw_file": original["raw_file"],
                "raw_row": original["raw_row"],
                "reject_reason": reason,
                "raw_record_json": json.dumps(
                    original.to_dict(),
                    ensure_ascii=False
                )
            })

        log_change(
            source,
            "reject_rows",
            "row",
            reason,
            mask.sum()
        )

        df = df.loc[~mask].copy()


    # ==================================================
    # 3. Normalize Missing Values
    # ==================================================

    for column in df.columns:

        if column in ["raw_file", "raw_row"]:
            continue

        mask = df[column].str.strip().isin(
            ["", "M", "NaN", "None", "null"]
        )

        if mask.any():

            before = df.loc[mask, column].iloc[0]

            for idx in df.index[mask]:

                missing_changes.setdefault(
                    idx, []
                ).append(column)

            df.loc[mask, column] = pd.NA

            log_change(
                source,
                "normalize_missing",
                column,
                "Convert missing markers to null",
                mask.sum(),
                before,
                "NULL"
            )

    for idx, columns in missing_changes.items():

        row_changes.append({

            "source": source,
            "raw_file": raw.loc[idx, "raw_file"],
            "raw_row": raw.loc[idx, "raw_row"],
            "step": "normalize_missing",
            "columns": ",".join(columns),
            "detail": "Missing markers normalized to null"
        })


    # ==================================================
    # 4. Select Source Schema
    # ==================================================

    if source == "air_quality":

        timestamp_column = "time"
        station_column = "station_id"

        date_format = "%Y-%m-%dT%H:%M"

        numeric_columns = [
            "pm2_5",
            "pm10",
            "grid_latitude",
            "grid_longitude"
        ]

    elif source == "historical_weather":

        timestamp_column = "time"
        station_column = "station_id"

        date_format = "%Y-%m-%dT%H:%M"

        numeric_columns = [
            "temperature_2m",
            "relative_humidity_2m",
            "wind_speed_10m",
            "grid_latitude",
            "grid_longitude"
        ]

    else:

        timestamp_column = "valid"
        station_column = "station"

        date_format = "%Y-%m-%d %H:%M"

        numeric_columns = [
            "lat", "lon", "tmpf", "dwpf",
            "relh", "drct", "sknt", "p01i",
            "alti", "mslp", "vsby", "gust",
            "skyl1", "skyl2", "skyl3", "skyl4",
            "feel"
        ]


    # ==================================================
    # 5. Validate Station and Date
    # ==================================================

    invalid_station = (
        df[station_column].isna()
        | df[station_column].ne(STATION)
    )

    reject_rows(
        invalid_station,
        "Invalid or unexpected station ID"
    )

    df["timestamp_utc"] = pd.to_datetime(
        df[timestamp_column],
        format=date_format,
        errors="coerce",
        utc=True
    )

    reject_rows(
        df["timestamp_utc"].isna(),
        "Invalid or missing timestamp"
    )

    start = pd.Timestamp(
        CONFIG["date_range"]["start_date"],
        tz="UTC"
    )

    end = pd.Timestamp(
        CONFIG["date_range"]["end_date"],
        tz="UTC"
    ) + pd.Timedelta(days=1)

    reject_rows(
        (df["timestamp_utc"] < start)
        | (df["timestamp_utc"] >= end),
        "Timestamp outside study period"
    )

    log_change(
        source,
        "datetime_conversion",
        timestamp_column,
        f"Parse explicit format {date_format} as UTC",
        len(df)
    )


    # ==================================================
    # 6. Duplicate Handling
    # ==================================================

    duplicates = df.duplicated(
        subset=[
            station_column,
            "timestamp_utc"
        ],
        keep="first"
    )

    reject_rows(
        duplicates,
        "Duplicate station-timestamp key"
    )


    # ==================================================
    # 7. Numeric Conversion
    # ==================================================

    def reject_field(idx, column, reason):

        value = df.loc[idx, column]

        rejected_values.append({

            "source": source,
            "raw_file": df.loc[idx, "raw_file"],
            "raw_row": df.loc[idx, "raw_row"],
            "timestamp_utc": df.loc[idx, "timestamp_utc"],
            "column": column,
            "rejected_value": value,
            "reject_reason": reason,
            "replacement": "NULL"
        })

        row_changes.append({

            "source": source,
            "raw_file": df.loc[idx, "raw_file"],
            "raw_row": df.loc[idx, "raw_row"],
            "step": "reject_value",
            "columns": column,
            "detail": reason
        })

    for column in numeric_columns:

        if column not in df.columns:
            continue

        numeric = pd.to_numeric(
            df[column],
            errors="coerce"
        )

        invalid = (
            df[column].notna()
            & (
                numeric.isna()
                | ~np.isfinite(
                    numeric.astype(float)
                )
            )
        )

        if source == "air_quality" and column in [
            "pm2_5", "pm10"
        ]:

            reject_rows(
                invalid,
                f"Invalid numeric pollutant: {column}"
            )

            numeric = numeric.loc[df.index]

        else:

            for idx in df.index[invalid]:

                reject_field(
                    idx,
                    column,
                    "Invalid numeric value"
                )

            numeric = numeric.mask(invalid)

        df[column] = numeric

        log_change(
            source,
            "numeric_conversion",
            column,
            "Convert column to numeric dtype",
            df[column].notna().sum()
        )


    # ==================================================
    # 8. Physical Range Screening
    # ==================================================

    for column, limits in LIMITS.items():

        if column not in df.columns:
            continue

        minimum, maximum = limits

        invalid = (
            df[column].notna()
            & (
                (df[column] < minimum)
                | (df[column] > maximum)
            )
        ).fillna(False)

        reason = (
            f"Outside configured screening range "
            f"[{minimum}, {maximum}]"
        )

        if source == "air_quality":

            reject_rows(
                invalid,
                f"{column}: {reason}"
            )

        else:

            before = (
                df.loc[invalid, column].iloc[0]
                if invalid.any()
                else ""
            )

            for idx in df.index[invalid]:

                reject_field(
                    idx,
                    column,
                    reason
                )

            df.loc[invalid, column] = np.nan

            log_change(
                source,
                "physical_range_screening",
                column,
                reason,
                invalid.sum(),
                before,
                "NULL"
            )


    # ==================================================
    # 9. Pollutant Consistency
    # ==================================================

    if source == "air_quality":

        reject_rows(
            df["pm2_5"] > df["pm10"],
            "PM2.5 greater than PM10"
        )


    # ==================================================
    # 10. Missing Value Policy
    # ==================================================

    empty_columns = [
        col for col in df.columns
        if df[col].isna().all()
    ]

    for column in empty_columns:

        log_change(
            source,
            "column_assessment",
            column,
            "Entire column missing; preserved for audit",
            len(df)
        )

    log_change(
        source,
        "missing_policy",
        "all",
        "Preserve missing values; no interpolation "
        "or fabricated observations",
        0
    )

    df = df.sort_values(
        "timestamp_utc"
    ).reset_index(drop=True)

    df.to_csv(
        INTERIM / f"cleaned_{source}.csv",
        index=False
    )

    dropped = sum(
        row["source"] == source
        for row in rejected_rows
    )

    invalid_fields = sum(
        row["source"] == source
        for row in rejected_values
    )

    assert raw_count == len(df) + dropped

    summaries.append({

        "source": source,
        "raw_rows": raw_count,
        "clean_rows": len(df),
        "rejected_rows": dropped,
        "rejected_values": invalid_fields,
        "fully_missing_columns": len(empty_columns),
        "remaining_missing_values": int(
            df.isna().sum().sum()
        )
    })

    return df


# ==================================================
# 11. Execute Cleaning and Save Reports
# ==================================================

def main():

    for source in [
        "air_quality",
        "historical_weather",
        "airport_metar"
    ]:

        clean_source(source)

    summary = pd.DataFrame(summaries)

    summary.to_csv(
        REPORTS / "cleaning_summary.csv",
        index=False
    )

    pd.DataFrame(change_log).to_csv(
        REPORTS / "cleaning_changelog.csv",
        index=False
    )

    pd.DataFrame(
        row_changes,
        columns=[
            "source",
            "raw_file",
            "raw_row",
            "step",
            "columns",
            "detail"
        ]
    ).to_csv(
        REPORTS / "cleaning_row_events.csv",
        index=False
    )

    pd.DataFrame(
        rejected_rows,
        columns=[
            "source",
            "raw_file",
            "raw_row",
            "reject_reason",
            "raw_record_json"
        ]
    ).to_csv(
        REJECTED / "rejected_rows.csv",
        index=False
    )

    pd.DataFrame(
        rejected_values,
        columns=[
            "source",
            "raw_file",
            "raw_row",
            "timestamp_utc",
            "column",
            "rejected_value",
            "reject_reason",
            "replacement"
        ]
    ).to_csv(
        REJECTED / "rejected_values.csv",
        index=False
    )

    report_path = REPORTS / "data_quality_report.md"

    report = report_path.read_text(
        encoding="utf-8"
    ).split("## Cleaning Results")[0]

    report += (
        "\n\n## Cleaning Results\n\n"
        "```\n"
        + summary.to_string(index=False)
        + "\n```\n\n"
        "Missing observations were not interpolated. "
        "Suspicious weather values were replaced with "
        "null and recorded separately. "
        "Rejected rows are preserved with reasons. "
        "Fully missing columns remain in the cleaned "
        "source for audit purposes.\n"
    )

    report_path.write_text(
        report,
        encoding="utf-8"
    )

    print("\n========== CLEANING SUMMARY ==========")

    print(summary.to_string(index=False))

    print("\nCleaning completed successfully.")


if __name__ == "__main__":
    main()

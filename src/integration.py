
import pandas as pd
import yaml

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INTERIM = ROOT / "data/interim"
REPORTS = ROOT / "reports"

with open(ROOT / "config.yaml", encoding="utf-8") as f:
    CONFIG = yaml.safe_load(f)


def load_source(source):

    df = pd.read_csv(
        INTERIM / f"transformed_{source}.csv",
        low_memory=False
    )

    df["timestamp_utc"] = pd.to_datetime(
        df["timestamp_utc"],
        utc=True
    )

    return df


def main():

    air = load_source("air_quality")

    weather = load_source("historical_weather")

    metar = load_source("airport_metar")

    metadata = pd.read_csv(
        INTERIM / "station_metadata.csv"
    )

    counts = []

    # ==============================================
    # 1. Prepare Air Quality
    # ==============================================

    air = air.rename(columns={

        "raw_file": "air_raw_file",
        "raw_row": "air_raw_row",
        "grid_latitude": "air_grid_latitude",
        "grid_longitude": "air_grid_longitude",
        "time": "air_source_time"
    })

    # ==============================================
    # 2. Prepare Historical Weather
    # ==============================================

    weather = weather[[
        "station_id",
        "timestamp_utc",
        "temperature_2m",
        "relative_humidity_2m",
        "wind_speed_10m",
        "grid_latitude",
        "grid_longitude",
        "raw_file",
        "raw_row"
    ]].rename(columns={

        "raw_file": "weather_raw_file",
        "raw_row": "weather_raw_row",
        "grid_latitude": "weather_grid_latitude",
        "grid_longitude": "weather_grid_longitude"
    })

    # ==============================================
    # 3. Exact Hourly Merge
    # ==============================================

    hourly = air.merge(

        weather,

        on=["station_id", "timestamp_utc"],

        how="outer",

        validate="one_to_one",

        indicator="weather_match_status"
    )

    status = hourly[
        "weather_match_status"
    ].value_counts()

    counts.append({

        "stage": "Air Quality + Historical Weather",
        "cardinality": "one-to-one",
        "left_rows": len(air),
        "right_rows": len(weather),
        "output_rows": len(hourly),
        "matched_left": int(status.get("both", 0)),
        "matched_right": int(status.get("both", 0)),
        "left_only": int(status.get("left_only", 0)),
        "right_only": int(status.get("right_only", 0))
    })

    hourly.loc[
        hourly["weather_match_status"] == "right_only"
    ].to_csv(
        INTERIM / "unmatched_weather.csv",
        index=False
    )

    # Preserve Air Quality as the primary dataset
    hourly = hourly.loc[
        hourly["weather_match_status"] != "right_only"
    ].copy()

    # ==============================================
    # 4. Prepare Airport METAR
    # ==============================================

    metar = metar[[
        "station",
        "timestamp_utc",
        "lat",
        "lon",
        "relh",
        "drct",
        "airport_temperature_c",
        "airport_dewpoint_c",
        "airport_wind_speed_kmh",
        "airport_pressure_hpa",
        "airport_visibility_km",
        "metar",
        "dust_flag",
        "sand_flag",
        "haze_flag",
        "dusty_report",
        "detected_weather_codes",
        "raw_file",
        "raw_row"
    ]].rename(columns={

        "station": "station_id",
        "timestamp_utc": "metar_timestamp_utc",
        "lat": "metar_latitude",
        "lon": "metar_longitude",
        "relh": "airport_relative_humidity",
        "drct": "airport_wind_direction",
        "dusty_report": "dusty_hour",
        "raw_file": "metar_raw_file",
        "raw_row": "metar_raw_row"
    })

    metar["metar_station_id"] = metar["station_id"]

    assert not hourly.duplicated(
        ["station_id", "timestamp_utc"]
    ).any()

    assert not metar.duplicated(
        ["station_id", "metar_timestamp_utc"]
    ).any()

    # ==============================================
    # 5. Nearest METAR Merge - 30 Minutes
    # ==============================================

    tolerance = pd.Timedelta(
        minutes=CONFIG["integration"][
            "metar_tolerance_minutes"
        ]
    )

    left_rows = len(hourly)

    merged = pd.merge_asof(

        hourly.sort_values("timestamp_utc"),

        metar.sort_values("metar_timestamp_utc"),

        left_on="timestamp_utc",

        right_on="metar_timestamp_utc",

        by="station_id",

        direction="nearest",

        tolerance=tolerance
    )

    merged["metar_time_diff_minutes"] = (

        (
            merged["timestamp_utc"]
            - merged["metar_timestamp_utc"]
        ).abs().dt.total_seconds() / 60

    )

    matched = merged["metar_timestamp_utc"].notna()

    merged["metar_match_status"] = "left_only"

    merged.loc[
        matched,
        "metar_match_status"
    ] = "matched"

    selected_metar = merged.loc[
        matched,
        ["metar_raw_file", "metar_raw_row"]
    ].drop_duplicates()

    unused_metar = metar.merge(

        selected_metar,

        on=["metar_raw_file", "metar_raw_row"],

        how="left",

        validate="one_to_one",

        indicator=True
    )

    unused_metar = unused_metar[
        unused_metar["_merge"] == "left_only"
    ].drop(columns="_merge")

    unused_metar.to_csv(
        INTERIM / "unmatched_metar_reports.csv",
        index=False
    )

    counts.append({

        "stage": "Hourly Dataset + Airport METAR",
        "cardinality": "nearest; at most one report per hour",
        "left_rows": left_rows,
        "right_rows": len(metar),
        "output_rows": len(merged),
        "matched_left": int(matched.sum()),
        "matched_right": len(selected_metar),
        "left_only": int((~matched).sum()),
        "right_only": len(unused_metar)
    })

    assert len(merged) == left_rows

    # ==============================================
    # 6. Integrate Scraped Station Metadata
    # ==============================================

    metadata = metadata[[
        "station_id",
        "station_name",
        "latitude",
        "longitude",
        "elevation_m",
        "raw_file",
        "raw_table_row"
    ]].rename(columns={

        "latitude": "station_latitude",
        "longitude": "station_longitude",
        "raw_file": "metadata_raw_file",
        "raw_table_row": "metadata_raw_table_row"
    })

    left_rows = len(merged)

    merged = merged.merge(

        metadata,

        on="station_id",

        how="left",

        validate="many_to_one",

        indicator="metadata_match_status"
    )

    matched_metadata = (
        merged["metadata_match_status"] == "both"
    )

    matched_stations = merged.loc[
        matched_metadata, "station_id"
    ].nunique()

    counts.append({

        "stage": "Station Metadata",
        "cardinality": "many-to-one",
        "left_rows": left_rows,
        "right_rows": len(metadata),
        "output_rows": len(merged),
        "matched_left": int(matched_metadata.sum()),
        "matched_right": matched_stations,
        "left_only": int((~matched_metadata).sum()),
        "right_only": len(metadata) - matched_stations
    })

    # ==============================================
    # 7. Export Integration Results
    # ==============================================

    for column in [
        "air_raw_row",
        "weather_raw_row",
        "metar_raw_row"
    ]:

        merged[column] = merged[column].astype("Int64")

    merged = merged.sort_values(
        ["timestamp_utc", "station_id"]
    )

    merged.to_csv(
        INTERIM / "integrated_hourly.csv",
        index=False
    )

    integration_summary = pd.DataFrame(counts)

    integration_summary.to_csv(
        REPORTS / "integration_counts.csv",
        index=False
    )

    report = (
        "# Integration Report\n\n"
        "Exact integration keys: station_id and timestamp_utc.\n\n"
        "METAR reports are matched to the nearest hourly "
        "timestamp within 30 minutes for the same station.\n\n"
        "The requested station ID is used instead of "
        "matching model grid coordinates exactly.\n\n"
        "Station metadata is joined by exact station ID. "
        "Fuzzy matching is not necessary.\n\n"
        "A METAR report may be reused when equally close "
        "to more than one hourly timestamp.\n\n"
        "Unused METAR reports are preserved separately.\n\n"
        "```\n"
        + integration_summary.to_string(index=False)
        + "\n```\n"
    )

    (REPORTS / "integration_report.md").write_text(
        report,
        encoding="utf-8"
    )

    print("\n========== INTEGRATION SUMMARY ==========")

    print(integration_summary.to_string(index=False))

    print("\nFinal Hourly Rows:", len(merged))

    print(
        "Maximum METAR Difference:",
        merged["metar_time_diff_minutes"].max()
    )

    print("\nIntegration completed successfully!")


if __name__ == "__main__":
    main()

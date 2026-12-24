
import re
import pandas as pd
import yaml

from pathlib import Path
from zoneinfo import ZoneInfo


ROOT = Path(__file__).resolve().parents[1]

with open(ROOT / "config.yaml", encoding="utf-8") as f:
    CONFIG = yaml.safe_load(f)

INTERIM = ROOT / "data/interim"
REPORTS = ROOT / "reports"

CAIRO_TZ = ZoneInfo(
    CONFIG["project"]["local_timezone"]
)


# ==================================================
# 1. Date and Time Transformation
# ==================================================

def load_cleaned(source):

    df = pd.read_csv(
        INTERIM / f"cleaned_{source}.csv",
        low_memory=False
    )

    df["timestamp_utc"] = pd.to_datetime(
        df["timestamp_utc"],
        format="ISO8601",
        utc=True,
        errors="raise"
    )

    return df


def add_date_features(df):

    df = df.copy()

    df["timestamp_cairo"] = (
        df["timestamp_utc"]
        .dt.tz_convert(CAIRO_TZ)
    )

    df["date_utc"] = (
        df["timestamp_utc"].dt.date
    )

    df["hour_utc"] = (
        df["timestamp_utc"].dt.hour
    )

    df["local_date"] = (
        df["timestamp_cairo"].dt.date
    )

    df["local_hour"] = (
        df["timestamp_cairo"].dt.hour
    )

    df["utc_offset_minutes"] = (
        df["timestamp_cairo"].map(
            lambda x: int(
                x.utcoffset().total_seconds() / 60
            )
        )
    )

    return df


# ==================================================
# 2. Daylight Saving Time Audit
# ==================================================

def audit_dst(air):

    timeline = air.sort_values(
        "timestamp_utc"
    ).copy()

    timeline["local_wall_time"] = (
        timeline["timestamp_cairo"]
        .dt.tz_localize(None)
    )

    timeline["previous_utc"] = (
        timeline["timestamp_utc"].shift()
    )

    timeline["previous_local"] = (
        timeline["local_wall_time"].shift()
    )

    timeline["local_difference_hours"] = (
        timeline["local_wall_time"]
        .diff()
        .dt.total_seconds() / 3600
    )

    timeline["utc_difference_hours"] = (
        timeline["timestamp_utc"]
        .diff()
        .dt.total_seconds() / 3600
    )

    offset_changed = (
        timeline["utc_offset_minutes"]
        .diff().fillna(0).ne(0)
    )

    transitions = timeline.loc[
        offset_changed,
        [
            "previous_utc",
            "timestamp_utc",
            "previous_local",
            "local_wall_time",
            "utc_offset_minutes",
            "utc_difference_hours",
            "local_difference_hours"
        ]
    ].copy()

    transitions["event"] = transitions[
        "local_difference_hours"
    ].map(
        lambda x:
        "Spring forward" if x > 1
        else "Fall back"
    )

    transitions["missing_local_hours"] = (
        transitions["local_difference_hours"]
        - transitions["utc_difference_hours"]
    ).clip(lower=0)

    transitions["repeated_local_hours"] = (
        transitions["utc_difference_hours"]
        - transitions["local_difference_hours"]
    ).clip(lower=0)

    transitions.to_csv(
        REPORTS / "dst_transition_log.csv",
        index=False
    )

    missing_hours = int(
        transitions["missing_local_hours"].sum()
    )

    repeated_hours = int(
        transitions["repeated_local_hours"].sum()
    )

    repeated_rows = int(
        timeline["local_wall_time"]
        .duplicated(keep=False).sum()
    )

    dst_rows = int(
        (timeline["utc_offset_minutes"] == 180)
        .sum()
    )

    note = f"""
# Daylight Saving Time Handling

All primary source timestamps were collected in UTC.

Local Cairo timestamps were derived using Africa/Cairo
and the IANA timezone database.

Detected DST transitions: {len(transitions)}

Missing local clock hours: {missing_hours}

Repeated local clock hours: {repeated_hours}

Rows sharing repeated local timestamps: {repeated_rows}

Hourly records with UTC+3 offset: {dst_rows}

Rows removed because of DST: 0

UTC timestamps remain the unique integration key.
Skipped local clock hours are not fabricated.
Repeated local hours are distinguished by their UTC timestamps.

Detailed transitions are saved in dst_transition_log.csv.
"""

    (REPORTS / "daylight_saving_note.md").write_text(
        note,
        encoding="utf-8"
    )

    print("\nDST Transitions:")
    print(transitions.to_string(index=False))


# ==================================================
# 3. Missing Hour and Gap Audit
# ==================================================

def audit_missing_hours(air):

    start = pd.Timestamp(
        CONFIG["date_range"]["start_date"],
        tz="UTC"
    )

    end = pd.Timestamp(
        CONFIG["date_range"]["end_date"],
        tz="UTC"
    ) + pd.Timedelta(days=1)

    expected = pd.date_range(
        start,
        end,
        freq="h",
        inclusive="left"
    )

    indexed = air.set_index("timestamp_utc")

    missing_timestamps = expected.difference(
        indexed.index
    )

    timeline = indexed.reindex(expected)

    gap_records = []

    for pollutant in ["pm2_5", "pm10"]:

        missing = timeline[pollutant].isna()

        groups = missing.ne(
            missing.shift(fill_value=False)
        ).cumsum()

        for _, gap in timeline.loc[
            missing
        ].groupby(groups[missing]):

            gap_records.append({

                "pollutant": pollutant,
                "start_utc": gap.index.min(),
                "end_utc": gap.index.max(),
                "gap_hours": len(gap),
                "action": "Leave missing",
                "longer_than_3_hours": len(gap) > 3
            })

    pd.DataFrame(
        gap_records,
        columns=[
            "pollutant",
            "start_utc",
            "end_utc",
            "gap_hours",
            "action",
            "longer_than_3_hours"
        ]
    ).to_csv(
        REPORTS / "missing_hour_gaps.csv",
        index=False
    )

    print("\nExpected Hours:", len(expected))
    print("Missing Timestamps:", len(missing_timestamps))
    print("Missing Pollutant Gaps:", len(gap_records))


# ==================================================
# 4. METAR Text Processing
# ==================================================

WEATHER_GROUP = re.compile(
    r"^(?:[-+]|VC)?"
    r"(?:MI|PR|BC|DR|BL|SH|TS|FZ)?"
    r"(?:DZ|RA|SN|SG|IC|PL|GR|GS|UP|BR|FG|"
    r"FU|VA|DU|SA|HZ|PY|PO|SQ|FC|SS|DS){1,3}$"
)


def extract_weather_codes(text):

    if pd.isna(text) or not str(text).strip():

        return {
            "dust_flag": pd.NA,
            "sand_flag": pd.NA,
            "haze_flag": pd.NA,
            "dusty_report": pd.NA,
            "detected_weather_codes": pd.NA
        }

    text = re.split(
        r"\b(?:RMK|TEMPO|BECMG|NOSIG|PROB30|PROB40)\b",
        str(text).upper()
    )[0]

    tokens = text.split()

    weather_codes = [
        token for token in tokens
        if WEATHER_GROUP.fullmatch(token)
    ]

    dust = any(
        "DU" in code or "DS" in code or "PO" in code
        for code in weather_codes
    )

    sand = any(
        "SA" in code or "SS" in code
        for code in weather_codes
    )

    haze = any(
        "HZ" in code
        for code in weather_codes
    )

    return {
        "dust_flag": dust,
        "sand_flag": sand,
        "haze_flag": haze,
        "dusty_report": dust or sand or haze,
        "detected_weather_codes": " ".join(
            weather_codes
        )
    }


# ==================================================
# 5. Text Processing Tests
# ==================================================

def test_weather_codes():

    tests = [
        ("HECA 011200Z CAVOK", False),
        ("HECA 011200Z 4000 DU", True),
        ("HECA 011200Z 3000 BLSA", True),
        ("HECA 011200Z 5000 HZ", True),
        ("HECA 011200Z 2000 DS", True),
        ("HECA 011200Z 9999 RA", False),
        ("HECA 011200Z CAVOK TEMPO 3000 SA", False)
    ]

    results = []

    for text, expected in tests:

        actual = extract_weather_codes(
            text
        )["dusty_report"]

        results.append({

            "input": text,
            "expected": expected,
            "actual": actual,
            "passed": actual == expected
        })

    results_df = pd.DataFrame(results)

    results_df.to_csv(
        REPORTS / "text_processing_tests.csv",
        index=False
    )

    assert results_df["passed"].all()

    print("\nText Processing Tests:",
          f"{len(results_df)}/{len(results_df)} passed")


# ==================================================
# 6. METAR Unit Conversion
# ==================================================

def transform_metar(metar):

    metar = metar.copy()

    metar["airport_temperature_c"] = (
        (metar["tmpf"] - 32) * 5 / 9
    )

    metar["airport_dewpoint_c"] = (
        (metar["dwpf"] - 32) * 5 / 9
    )

    metar["airport_wind_speed_kmh"] = (
        metar["sknt"] * 1.852
    )

    metar["airport_pressure_hpa"] = (
        metar["alti"] * 33.8638866667
    )

    metar["airport_visibility_km"] = (
        metar["vsby"] * 1.609344
    )

    text_features = pd.DataFrame(
        metar["metar"].map(
            extract_weather_codes
        ).tolist(),
        index=metar.index
    )

    return pd.concat(
        [metar, text_features],
        axis=1
    )


# ==================================================
# 7. Reshape Pollutants into Long Format
# ==================================================

def reshape_pollutants(air):

    long_df = air.melt(

        id_vars=[
            "station_id",
            "timestamp_utc",
            "date_utc",
            "raw_file",
            "raw_row"
        ],

        value_vars=[
            "pm2_5",
            "pm10"
        ],

        var_name="pollutant",
        value_name="concentration"
    )

    long_df["unit"] = "ug/m3"

    return long_df.sort_values(
        ["timestamp_utc", "pollutant"]
    )


# ==================================================
# 8. Daily Pollution Aggregation
# ==================================================

def daily_aggregation(air):

    return air.groupby(

        ["station_id", "date_utc"],

        as_index=False

    ).agg(

        pm2_5_mean=("pm2_5", "mean"),
        pm2_5_max=("pm2_5", "max"),

        pm10_mean=("pm10", "mean"),
        pm10_max=("pm10", "max"),

        hourly_records=("timestamp_utc", "count"),

        pm2_5_valid_hours=("pm2_5", "count"),
        pm10_valid_hours=("pm10", "count")
    )


# ==================================================
# 9. Run Transformation
# ==================================================

def main():

    air = add_date_features(
        load_cleaned("air_quality")
    )

    weather = add_date_features(
        load_cleaned("historical_weather")
    )

    metar = add_date_features(
        load_cleaned("airport_metar")
    )

    audit_dst(air)

    audit_missing_hours(air)

    test_weather_codes()

    metar = transform_metar(metar)

    pollutants_long = reshape_pollutants(air)

    daily = daily_aggregation(air)

    air.to_csv(
        INTERIM / "transformed_air_quality.csv",
        index=False
    )

    weather.to_csv(
        INTERIM / "transformed_historical_weather.csv",
        index=False
    )

    metar.to_csv(
        INTERIM / "transformed_airport_metar.csv",
        index=False
    )

    pollutants_long.to_csv(
        INTERIM / "pollutants_long.csv",
        index=False
    )

    daily.to_csv(
        INTERIM / "daily_pollution.csv",
        index=False
    )

    print("\n========== TRANSFORMATION SUMMARY ==========")

    print("Air Quality Rows:", len(air))
    print("Weather Rows:", len(weather))
    print("METAR Rows:", len(metar))
    print("Long Format Rows:", len(pollutants_long))
    print("Daily Summary Rows:", len(daily))

    print("\nDust Reports:",
          metar["dust_flag"].sum())

    print("Sand Reports:",
          metar["sand_flag"].sum())

    print("Haze Reports:",
          metar["haze_flag"].sum())

    print("Total Dusty Reports:",
          metar["dusty_report"].sum())

    print("\nTransformation completed successfully!")


if __name__ == "__main__":
    main()

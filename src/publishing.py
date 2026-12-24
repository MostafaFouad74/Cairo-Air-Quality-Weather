
import shutil
import pandas as pd

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

INTERIM = ROOT / "data/interim"
FINAL = ROOT / "data/final"

FINAL.mkdir(parents=True, exist_ok=True)


DESCRIPTIONS = {

    "station_id": "Study station identifier",
    "station_name": "Official station name",
    "station_latitude": "Airport station latitude",
    "station_longitude": "Airport station longitude",
    "elevation_m": "Station elevation above sea level",

    "timestamp_utc": "Unique hourly timestamp in UTC",
    "timestamp_cairo": "Timestamp in Africa/Cairo timezone",
    "date_utc": "Calendar date in UTC",
    "hour_utc": "Hour of day in UTC",
    "local_date": "Cairo local calendar date",
    "local_hour": "Cairo local hour",
    "utc_offset_minutes": "Local offset from UTC",

    "air_source_time": "Original API timestamp",

    "pm2_5": "Fine particulate matter concentration",
    "pm10": "Particulate matter concentration",

    "air_grid_latitude": "Air quality model grid latitude",
    "air_grid_longitude": "Air quality model grid longitude",

    "weather_grid_latitude": "Weather model grid latitude",
    "weather_grid_longitude": "Weather model grid longitude",

    "temperature_2m": "Model air temperature at 2 metres",
    "relative_humidity_2m": "Model relative humidity at 2 metres",
    "wind_speed_10m": "Model wind speed at 10 metres",

    "weather_match_status": "Exact weather merge status",

    "metar_timestamp_utc": "Matched airport report timestamp",
    "metar_station_id": "Matched airport station identifier",
    "metar_latitude": "Airport report latitude",
    "metar_longitude": "Airport report longitude",

    "airport_relative_humidity": "Airport relative humidity",
    "airport_wind_direction": "Airport wind direction",

    "airport_temperature_c": "Converted airport temperature",
    "airport_dewpoint_c": "Converted airport dewpoint",
    "airport_wind_speed_kmh": "Converted airport wind speed",
    "airport_pressure_hpa": "Converted airport altimeter pressure",
    "airport_visibility_km": "Converted airport visibility",

    "metar": "Original coded airport weather report",

    "dust_flag": "Dust detected in matched report",
    "sand_flag": "Sand detected in matched report",
    "haze_flag": "Haze detected in matched report",

    "dusty_hour": "Matched report contains dust, sand or haze",

    "detected_weather_codes": "Detected METAR weather codes",

    "metar_time_diff_minutes": "Absolute METAR matching time difference",

    "metar_match_status": "Nearest report merge status",

    "metadata_match_status": "Station metadata merge status",

    "air_raw_file": "Original air quality source file",
    "air_raw_row": "One-based air quality record position",

    "weather_raw_file": "Original historical weather source file",
    "weather_raw_row": "One-based weather record position",

    "metar_raw_file": "Original airport weather source file",
    "metar_raw_row": "One-based airport record position",

    "metadata_raw_file": "Cached original station HTML page",
    "metadata_raw_table_row": "Zero-based station table row position",

    "pollutant": "Pollutant identifier",
    "concentration": "Pollutant concentration",
    "unit": "Concentration measurement unit",

    "raw_file": "Original source file",
    "raw_row": "One-based source record position",

    "pm2_5_mean": "Daily mean PM2.5",
    "pm2_5_max": "Daily maximum PM2.5",

    "pm10_mean": "Daily mean PM10",
    "pm10_max": "Daily maximum PM10",

    "hourly_records": "Number of hourly records per day",

    "pm2_5_valid_hours": "Number of nonmissing PM2.5 hours",
    "pm10_valid_hours": "Number of nonmissing PM10 hours"
}


UNITS = {

    "pm2_5": "ug/m3",
    "pm10": "ug/m3",
    "concentration": "ug/m3",

    "pm2_5_mean": "ug/m3",
    "pm2_5_max": "ug/m3",
    "pm10_mean": "ug/m3",
    "pm10_max": "ug/m3",

    "temperature_2m": "C",
    "airport_temperature_c": "C",
    "airport_dewpoint_c": "C",

    "relative_humidity_2m": "%",
    "airport_relative_humidity": "%",

    "wind_speed_10m": "km/h",
    "airport_wind_speed_kmh": "km/h",

    "airport_wind_direction": "degrees",
    "airport_pressure_hpa": "hPa",
    "airport_visibility_km": "km",

    "elevation_m": "m",

    "metar_time_diff_minutes": "minutes",
    "utc_offset_minutes": "minutes"
}


def main():

    validation = pd.read_csv(
        ROOT / "reports/validation_results.csv"
    )

    assert validation["passed"].all(), \
        "Validation must pass before publishing."

    outputs = {

        "integrated_hourly.csv":
            "cairo_air_weather_hourly.csv",

        "pollutants_long.csv":
            "pollutants_long.csv",

        "daily_pollution.csv":
            "daily_pollution.csv"
    }

    dictionary = []

    for source_file, output_file in outputs.items():

        shutil.copyfile(
            INTERIM / source_file,
            FINAL / output_file
        )

        df = pd.read_csv(
            FINAL / output_file,
            low_memory=False
        )

        for column in df.columns:

            unit = UNITS.get(column, "")

            if "latitude" in column or "longitude" in column:
                unit = "degrees"

            data_type = str(df[column].dtype)

            if "timestamp" in column:
                data_type = "datetime ISO 8601"

            elif column in ["date_utc", "local_date"]:
                data_type = "date"

            elif column.endswith("_raw_row") or column == "raw_row":
                data_type = "integer (nullable)"

            elif column.endswith("_flag") or column == "dusty_hour":
                data_type = "boolean (nullable)"

            dictionary.append({

                "dataset": output_file,
                "column": column,
                "data_type": data_type,
                "unit": unit,
                "description": DESCRIPTIONS[column],
                "missing_count": int(
                    df[column].isna().sum()
                )
            })

        print(
            f"Published {output_file}: "
            f"{len(df):,} rows, {len(df.columns)} columns"
        )

    pd.DataFrame(dictionary).to_csv(
        FINAL / "data_dictionary.csv",
        index=False
    )

    print("Data dictionary created successfully!")
    print("Publishing completed successfully!")


if __name__ == "__main__":
    main()

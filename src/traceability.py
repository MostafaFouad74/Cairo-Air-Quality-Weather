
import json
import numpy as np
import pandas as pd

from pathlib import Path
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1]


def main():

    final = pd.read_csv(
        ROOT / "data/final/cairo_air_weather_hourly.csv",
        low_memory=False
    )

    changes = pd.read_csv(
        ROOT / "reports/cleaning_row_events.csv"
    )

    samples = final.sample(
        n=3,
        random_state=42
    )

    results = []

    for _, row in samples.iterrows():

        for prefix, source in [

            ("air", "air_quality"),

            ("weather", "historical_weather"),

            ("metar", "airport_metar")
        ]:

            raw_file = row[f"{prefix}_raw_file"]

            raw_row = row[f"{prefix}_raw_row"]

            if pd.isna(raw_file):

                results.append({

                    "final_timestamp": row["timestamp_utc"],
                    "source": source,
                    "raw_file": "",
                    "raw_row": "",
                    "verified": True,
                    "raw_record": "",
                    "processing": "No matching source record",
                    "row_changes": ""
                })

                continue

            path = ROOT / raw_file

            index = int(raw_row) - 1

            if prefix in ["air", "weather"]:

                with open(path, encoding="utf-8") as f:

                    hourly = json.load(f)["hourly"]

                original = {
                    column: values[index]
                    for column, values in hourly.items()
                }

                verified = (
                    pd.to_datetime(
                        original["time"],
                        utc=True
                    )
                    ==
                    pd.to_datetime(
                        row["timestamp_utc"],
                        utc=True
                    )
                )

                variables = (
                    ["pm2_5", "pm10"]
                    if prefix == "air"
                    else [
                        "temperature_2m",
                        "relative_humidity_2m",
                        "wind_speed_10m"
                    ]
                )

                for column in variables:

                    verified = verified and np.isclose(
                        original[column],
                        row[column],
                        equal_nan=True
                    )

            else:

                raw = pd.read_csv(
                    path,
                    comment="#",
                    dtype=str,
                    keep_default_na=False
                )

                original = raw.iloc[index].to_dict()

                verified = (

                    original["station"] == row["station_id"]

                    and original["metar"] == row["metar"]

                    and pd.to_datetime(
                        original["valid"],
                        utc=True
                    )
                    ==
                    pd.to_datetime(
                        row["metar_timestamp_utc"],
                        utc=True
                    )
                )

            events = changes.loc[

                (changes["source"] == source)

                & (changes["raw_file"] == raw_file)

                & (
                    changes["raw_row"].astype(str)
                    == str(int(raw_row))
                )
            ]

            results.append({

                "final_timestamp": row["timestamp_utc"],

                "source": source,

                "raw_file": raw_file,

                "raw_row": int(raw_row),

                "verified": bool(verified),

                "raw_record": json.dumps(
                    original,
                    ensure_ascii=False,
                    default=str
                ),

                "processing": (
                    "Numeric conversion; UTC parsing; "
                    "quality screening; transformation; "
                    "station and timestamp integration"
                ),

                "row_changes": events.to_json(
                    orient="records"
                )
            })

        # Trace station metadata to cached HTML

        path = ROOT / row["metadata_raw_file"]

        soup = BeautifulSoup(
            path.read_text(
                encoding="utf-8",
                errors="replace"
            ),
            "html.parser"
        )

        metadata_verified = False
        original_cells = []

        for table in soup.find_all("table"):

            rows = table.find_all("tr")

            index = int(row["metadata_raw_table_row"])

            if index < len(rows):

                cells = [
                    cell.get_text(" ", strip=True)
                    for cell in rows[index].find_all("td")
                ]

                if len(cells) >= 4 and cells[0] == row["station_id"]:

                    metadata_verified = (

                        np.isclose(
                            float(cells[2]),
                            row["station_latitude"]
                        )

                        and np.isclose(
                            float(cells[3]),
                            row["station_longitude"]
                        )
                    )

                    original_cells = cells

                    break

        results.append({

            "final_timestamp": row["timestamp_utc"],
            "source": "station_metadata",
            "raw_file": row["metadata_raw_file"],
            "raw_row": int(row["metadata_raw_table_row"]),
            "verified": metadata_verified,
            "raw_record": json.dumps(original_cells),
            "processing": "HTML parsing and exact station ID merge",
            "row_changes": ""
        })

    report = pd.DataFrame(results)

    report.to_csv(
        ROOT / "reports/traceability_examples.csv",
        index=False
    )

    assert report["verified"].all(), "Traceability test failed."

    print(report[[
        "final_timestamp",
        "source",
        "raw_row",
        "verified"
    ]].to_string(index=False))

    print("\n✓ Three random final rows traced successfully!")


if __name__ == "__main__":
    main()

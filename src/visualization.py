
import pandas as pd
import numpy as np
import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INTERIM = ROOT / "data/interim"
REPORTS = ROOT / "reports"
FIGURES = REPORTS / "figures"

FIGURES.mkdir(parents=True, exist_ok=True)

plt.style.use("seaborn-v0_8-whitegrid")


def save_figure(fig, filename):

    fig.tight_layout()

    fig.savefig(
        FIGURES / filename,
        dpi=200,
        bbox_inches="tight"
    )

    plt.close(fig)


def main():

    hourly = pd.read_csv(
        INTERIM / "integrated_hourly.csv",
        low_memory=False
    )

    daily = pd.read_csv(
        INTERIM / "daily_pollution.csv"
    )

    daily["date_utc"] = pd.to_datetime(
        daily["date_utc"]
    )

    notes = ["# Visualization Notes\n"]

    # ==============================================
    # Figure 01 - Pollution Episode
    # ==============================================

    peak = daily.loc[
        daily["pm2_5_max"].idxmax()
    ]

    peak_date = peak["date_utc"]

    episode = daily.loc[
        daily["date_utc"].between(
            peak_date - pd.Timedelta(days=7),
            peak_date + pd.Timedelta(days=7)
        )
    ]

    ax = episode.plot(
        x="date_utc",
        y=["pm2_5_mean", "pm2_5_max"],
        figsize=(12, 5),
        marker="o",
        color=["#2563eb", "#dc2626"]
    )

    ax.set_title("Daily PM2.5 During Peak Pollution Episode")
    ax.set_xlabel("Date (UTC)")
    ax.set_ylabel("PM2.5 (µg/m³)")
    ax.legend(["Daily mean", "Daily maximum"])

    save_figure(
        ax.figure,
        "01_pollution_episode.png"
    )

    notes.append(
        "## Figure 1 - Pollution Episode\n"
        f"The highest hourly PM2.5 was "
        f"{peak['pm2_5_max']:.2f} µg/m³ on "
        f"{peak_date.date()}, compared with a daily mean "
        f"of {peak['pm2_5_mean']:.2f} µg/m³. "
        "The daily maximum reveals peaks that "
        "the daily average may obscure.\n"
    )

    # ==============================================
    # Figure 02 - PM2.5 by Hour
    # ==============================================

    fig, ax = plt.subplots(figsize=(14, 6))

    hourly.boxplot(
        column="pm2_5",
        by="hour_utc",
        ax=ax,
        grid=False
    )

    fig.suptitle("")
    ax.set_title("PM2.5 Distribution by Hour of Day")
    ax.set_xlabel("Hour of Day (UTC)")
    ax.set_ylabel("PM2.5 (µg/m³)")

    save_figure(
        fig,
        "02_pm25_by_hour.png"
    )

    medians = hourly.groupby(
        "hour_utc"
    )["pm2_5"].median()

    notes.append(
        "## Figure 2 - Hourly Distribution\n"
        f"The highest median PM2.5 occurs at "
        f"{medians.idxmax():02d}:00 UTC, with "
        f"a median concentration of "
        f"{medians.max():.2f} µg/m³.\n"
    )

    # ==============================================
    # Figure 03 - PM2.5 vs Wind Speed
    # ==============================================

    ax = hourly.plot.scatter(
        x="wind_speed_10m",
        y="pm2_5",
        figsize=(10, 6),
        alpha=0.18,
        s=10,
        color="#0891b2"
    )

    ax.set_title("PM2.5 vs Wind Speed")
    ax.set_xlabel("Wind Speed (km/h)")
    ax.set_ylabel("PM2.5 (µg/m³)")

    save_figure(
        ax.figure,
        "03_pm25_vs_wind.png"
    )

    correlation = hourly[
        ["wind_speed_10m", "pm2_5"]
    ].corr().iloc[0, 1]

    notes.append(
        "## Figure 3 - PM2.5 and Wind Speed\n"
        f"The Pearson correlation is "
        f"{correlation:.3f}. "
        "This describes linear association, "
        "not causation.\n"
    )

    # ==============================================
    # Figure 04 - Missing Values Before and After
    # ==============================================

    profile = pd.read_csv(
        REPORTS / "raw_column_profile.csv"
    )

    after = []

    for source in [
        "air_quality",
        "historical_weather",
        "airport_metar"
    ]:

        clean = pd.read_csv(
            INTERIM / f"cleaned_{source}.csv",
            low_memory=False
        )

        for column in clean.columns:

            after.append({

                "source": source,

                "column": column,

                "after_percent": (
                    clean[column].isna().mean() * 100
                )
            })

    comparison = profile[[
        "source",
        "column",
        "missing_percent"
    ]].merge(

        pd.DataFrame(after),

        on=["source", "column"],

        how="inner",

        validate="one_to_one"
    )

    comparison = comparison.rename(
        columns={"missing_percent": "before_percent"}
    )

    comparison["label"] = (
        comparison["source"]
        + " / "
        + comparison["column"]
    )

    comparison.to_csv(
        REPORTS / "before_after_missingness.csv",
        index=False
    )

    chart_data = comparison.set_index(
        "label"
    )[[
        "before_percent",
        "after_percent"
    ]].sort_values("before_percent")

    ax = chart_data.plot.barh(
        figsize=(12, 16),
        color=["#64748b", "#0d9488"]
    )

    ax.set_title("Missing Values Before and After Cleaning")
    ax.set_xlabel("Missing Values (%)")
    ax.set_ylabel("Source / Column")
    ax.legend(["Before cleaning", "After cleaning"])

    save_figure(
        ax.figure,
        "04_missing_before_after.png"
    )

    increased = int(
        (
            comparison["after_percent"]
            > comparison["before_percent"] + 0.0001
        ).sum()
    )

    notes.append(
        "## Figure 4 - Missing Values\n"
        f"Missingness increased in {increased} columns "
        "after suspicious values were replaced with null. "
        "Missing observations were not artificially filled.\n"
    )

    # ==============================================
    # Figure 05 - PM2.5 Before and After Cleaning
    # ==============================================

    before_pm = pd.read_csv(
        INTERIM / "parsed_air_quality.csv"
    )["pm2_5"].dropna()

    after_pm = pd.read_csv(
        INTERIM / "cleaned_air_quality.csv"
    )["pm2_5"].dropna()

    bins = np.histogram_bin_edges(
        pd.concat([before_pm, after_pm]),
        bins=35
    )

    fig, axes = plt.subplots(
        1, 2,
        figsize=(13, 5),
        sharex=True,
        sharey=True
    )

    before_pm.plot.hist(
        bins=bins,
        ax=axes[0],
        color="#64748b"
    )

    after_pm.plot.hist(
        bins=bins,
        ax=axes[1],
        color="#0d9488"
    )

    axes[0].set_title("Before Cleaning")
    axes[1].set_title("After Cleaning")

    for ax in axes:
        ax.set_xlabel("PM2.5 (µg/m³)")
        ax.set_ylabel("Frequency")

    save_figure(
        fig,
        "05_pm25_before_after.png"
    )

    notes.append(
        "## Figure 5 - PM2.5 Before and After Cleaning\n"
        f"Valid PM2.5 observations changed from "
        f"{len(before_pm):,} to {len(after_pm):,}. "
        "The histograms use identical bins and axis scales.\n"
    )

    # ==============================================
    # Figure 06 - Integration Match Results
    # ==============================================

    integration = pd.read_csv(
        REPORTS / "integration_counts.csv"
    )

    main_merge = integration.loc[
        integration["stage"]
        == "Hourly Dataset + Airport METAR"
    ].iloc[0]

    match_counts = pd.Series({

        "Matched hourly rows":
            main_merge["matched_left"],

        "Unmatched hourly rows":
            main_merge["left_only"],

        "Unused METAR reports":
            main_merge["right_only"]
    })

    ax = match_counts.plot.bar(
        figsize=(10, 5),
        color=["#0d9488", "#dc2626", "#f59e0b"],
        rot=0
    )

    ax.set_title("Hourly and METAR Integration Results")
    ax.set_ylabel("Number of Rows or Reports")
    ax.bar_label(ax.containers[0], fmt="%.0f")

    save_figure(
        ax.figure,
        "06_integration_matches.png"
    )

    notes.append(
        "## Figure 6 - Integration Results\n"
        f"{int(main_merge['matched_left']):,} hourly rows "
        f"matched METAR reports, while "
        f"{int(main_merge['left_only']):,} remained unmatched. "
        f"The {int(main_merge['right_only']):,} unused "
        "METAR reports were preserved separately, not rejected.\n"
    )

    (REPORTS / "visualization_notes.md").write_text(
        "\n".join(notes),
        encoding="utf-8"
    )

    print("All 6 required figures created successfully!")


if __name__ == "__main__":
    main()

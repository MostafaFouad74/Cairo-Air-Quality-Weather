# Cairo Air Quality & Weather Dataset

Course: DSC 412 - Data Wrangling

Project: Idea 2 - Cairo Air Quality & Weather Dataset

Study period: 2022-08-04 to 2026-12-22

Study station: HECA - Cairo International Airport

## 1. Research Question

How do particulate matter concentrations vary with
weather conditions, dust, sand and haze at Cairo airport?

## 2. Data Sources

- Open-Meteo Air Quality API:
  https://open-meteo.com/en/docs/air-quality-api

- Open-Meteo Historical Weather API:
  https://open-meteo.com/en/docs/historical-weather-api

- Iowa Environmental Mesonet:
  https://mesonet.agron.iastate.edu/request/download.phtml

- Iowa Mesonet station metadata was extracted ethically
  from a public HTML page.

Open-Meteo, CAMS and the original weather data providers
are credited for their source data.

The original data was cleaned, transformed and integrated
for academic use.

Detailed evaluation: reports/source_evaluation.md

## 3. How to Run

Install dependencies:

    pip install -r requirements.txt

Run the complete offline pipeline:

    python src/pipeline.py

Run online data ingestion:

    python src/ingestion.py

The collected data did not require an API key.

The scraper uses an academic contact email provided
through the SCRAPER_CONTACT environment variable.

## 4. Row Counts and Reconciliation

                source  raw_rows  clean_rows  rejected_rows  rejected_values  fully_missing_columns  remaining_missing_values
           air_quality     38448       38448              0                0                      0                         0
    historical_weather     38448       38448              0                0                      0                         0
         airport_metar     75283       75283              0               10                     10                   1278344

Final hourly rows: 38,448

Final hourly columns: 51

Integration results:

                               stage                          cardinality  left_rows  right_rows  output_rows  matched_left  matched_right  left_only  right_only
    Air Quality + Historical Weather                           one-to-one      38448       38448        38448         38448          38448          0           0
      Hourly Dataset + Airport METAR nearest; at most one report per hour      38448       75283        38448         38228          38207        220       37076
                    Station Metadata                          many-to-one      38448           1        38448         38448              1          0           0

## 5. Key Cleaning Decisions

1. Convert missing markers to null.
2. Preserve missing values without interpolation.
3. Apply configurable physical screening thresholds.
4. Replace suspicious METAR values with null while
   preserving valid information from the same report.
5. Detect duplicate station-time keys.
6. Convert timestamps to UTC using explicit formats.
7. Preserve raw filenames and original record positions.
8. Keep model grid coordinates separate from station coordinates.

## 6. Figures and Findings

# Visualization Notes

## Figure 1 - Pollution Episode
The highest hourly PM2.5 was 155.50 µg/m³ on 2026-03-14, compared with a daily mean of 58.12 µg/m³. The daily maximum reveals peaks that the daily average may obscure.

## Figure 2 - Hourly Distribution
The highest median PM2.5 occurs at 05:00 UTC, with a median concentration of 19.30 µg/m³.

## Figure 3 - PM2.5 and Wind Speed
The Pearson correlation is -0.108. This describes linear association, not causation.

## Figure 4 - Missing Values
Missingness increased in 2 columns after suspicious values were replaced with null. Missing observations were not artificially filled.

## Figure 5 - PM2.5 Before and After Cleaning
Valid PM2.5 observations changed from 38,448 to 38,448. The histograms use identical bins and axis scales.

## Figure 6 - Integration Results
38,228 hourly rows matched METAR reports, while 220 remained unmatched. The 37,076 unused METAR reports were preserved separately, not rejected.


## 7. Limitations

- The data represents the HECA study location, not every
  neighborhood in Greater Cairo.
- Air quality and historical weather data are model-based.
- Airport METAR observations have irregular reporting times.
- Some METAR fields contain missing values.
- Dusty-hour flags describe the nearest matched report.
- Correlation does not establish causation.
- External data availability may change.
- Screening thresholds are quality-control rules, not
  absolute physical or medical limits.

Validation checks passed:
15/15

## 8. Team Roles

| Team Member | Responsibility |
|---|---|
| Abdel Rahman Badawi | Data Ingestion |
| Mahmoud Emad El-Din Mahmoud | Data Profiling |
| Mahmoud Mohamed Ibrahim | Data Cleaning |
| Mostafa Fouad Mostafa Kamal | Validation & Publishing & Pipeline |
|Yousef Rajab Jaber | Web Scraping & Text Processing |
| Youssef Abdel Halim Ramadan | Transformation & Integration & Visualization |

Each member is responsible for reviewing, testing,
and contributing to the assigned project stage.

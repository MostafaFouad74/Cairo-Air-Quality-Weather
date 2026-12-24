
# Data Source Evaluation

## 1. Open-Meteo Air Quality API

- Reliability: CAMS atmospheric composition model data.
- Format: JSON with parallel hourly arrays.
- Variables: PM2.5 and PM10.
- Units: micrograms per cubic meter.
- Accessibility: Successful HTTP 200 response.
- Readability: Structured JSON, easily converted into tables.
- Cleanliness: Missing values and potentially extreme concentrations.
- Longevity: Public service; availability is not guaranteed permanently.
- Historical discovery: First valid tested reading was August 4, 2022.
- Limitation: Model-based estimates, not direct local sensor measurements.

## 2. Open-Meteo Historical Weather API

- Reliability: Historical atmospheric reanalysis data.
- Format: JSON with parallel hourly arrays.
- Variables: Temperature, relative humidity and wind speed.
- Accessibility: Successful HTTP 200 response.
- Readability: Structured and machine-readable.
- Cleanliness: Potential missing and invalid values.
- Longevity: Historical archive maintained by an external provider.
- Historical test: 168 valid hourly records out of 168.
- Recent test: 336 valid hourly records out of 336.
- Limitation: Grid-based estimates may differ from airport observations.

## 3. Iowa Environmental Mesonet - Airport METAR

- Reliability: Archived airport weather observations.
- Format: Downloadable CSV.
- Station: HECA - Cairo International Airport.
- Accessibility: Successful HTTP 200 response.
- Readability: Tabular data with coded meteorological text.
- Cleanliness: Missing values represented by M,
  irregular reporting intervals and potential duplicates.
- Longevity: Maintained historical meteorological archive.
- Historical test: 308 reports.
- Recent test: 673 reports.
- Limitation: Airport observations represent a specific location,
  not every neighborhood in Greater Cairo.

## Study Scope

Start date: 2022-08-04
End date: 2026-12-22
Station: HECA
Latitude: 30.1114
Longitude: 31.4139

Boundary samples from all three sources were successfully verified.
Full-period completeness will be assessed during data profiling.

# Data Quality Report

## Raw Data Integrity
All 112 manifest files verified.

## Dataset Summary
```
            source  rows  columns  exact_duplicate_rows  duplicate_keys  total_missing_values
       air_quality 38448        6                     0               0                     0
historical_weather 38448        7                     0               0                     0
     airport_metar 75283       32                     0               0               1278334
```

## Missing Values and Numeric Ranges
```
            source               column   dtype  total_rows  missing_count  missing_percent  unique_values  numeric_min  numeric_max  numeric_mean  invalid_numeric_count
       air_quality                 time  object       38448              0           0.0000          38448          NaN          NaN           NaN                    NaN
       air_quality                pm2_5 float64       38448              0           0.0000            638     0.400000   155.500000     17.958427                    0.0
       air_quality                 pm10 float64       38448              0           0.0000           1165     0.600000   914.600000     40.440085                    0.0
       air_quality           station_id  object       38448              0           0.0000              1          NaN          NaN           NaN                    NaN
       air_quality        grid_latitude float64       38448              0           0.0000              1    30.099998    30.099998     30.099998                    0.0
       air_quality       grid_longitude float64       38448              0           0.0000              1    31.400010    31.400010     31.400010                    0.0
historical_weather                 time  object       38448              0           0.0000          38448          NaN          NaN           NaN                    NaN
historical_weather       temperature_2m float64       38448              0           0.0000            384     5.200000    44.200000     23.295108                    0.0
historical_weather relative_humidity_2m   int64       38448              0           0.0000             96     5.000000   100.000000     50.359134                    0.0
historical_weather       wind_speed_10m float64       38448              0           0.0000            386     0.000000    47.900000     11.661486                    0.0
historical_weather           station_id  object       38448              0           0.0000              1          NaN          NaN           NaN                    NaN
historical_weather        grid_latitude float64       38448              0           0.0000              1    30.123022    30.123022     30.123022                    0.0
historical_weather       grid_longitude float64       38448              0           0.0000              1    31.436916    31.436916     31.436916                    0.0
     airport_metar              station  object       75283              0           0.0000              1          NaN          NaN           NaN                    NaN
     airport_metar                valid  object       75283              0           0.0000          75283          NaN          NaN           NaN                    NaN
     airport_metar                  lon  object       75283              0           0.0000              1    31.413900    31.413900     31.413900                    0.0
     airport_metar                  lat  object       75283              0           0.0000              1    30.111400    30.111400     30.111400                    0.0
     airport_metar                 tmpf  object       75283             31           0.0412             37    44.600000   109.400000     74.589523                    0.0
     airport_metar                 dwpf  object       75283             34           0.0452             41     6.800000    78.800000     53.768760                    0.0
     airport_metar                 relh  object       75283             34           0.0452           1478     3.980000   100.000000     52.313678                    0.0
     airport_metar                 drct  object       75283            587           0.7797             50     0.000000   360.000000    180.467843                    0.0
     airport_metar                 sknt  object       75283             37           0.0491             47     0.000000   164.000000      7.343329                    0.0
     airport_metar                 p01i  object       75283              0           0.0000              1     0.000000     0.000000      0.000000                    0.0
     airport_metar                 alti  object       75283             22           0.0292             36     0.300000    30.390000     29.937237                    0.0
     airport_metar                 mslp  object       75283          75283         100.0000              0          NaN          NaN           NaN                    0.0
     airport_metar                 vsby  object       75283             27           0.0359             34     0.030000     6.210000      5.371802                    0.0
     airport_metar                 gust  object       75283          75089          99.7423             23    13.000000    36.000000     21.268041                    0.0
     airport_metar                skyc1  object       75283          38208          50.7525              6          NaN          NaN           NaN                    NaN
     airport_metar                skyc2  object       75283          70272          93.3438              5          NaN          NaN           NaN                    NaN
     airport_metar                skyc3  object       75283          75169          99.8486              3          NaN          NaN           NaN                    NaN
     airport_metar                skyc4  object       75283          75283         100.0000              0          NaN          NaN           NaN                    NaN
     airport_metar                skyl1  object       75283          52366          69.5589             12          NaN          NaN           NaN                    NaN
     airport_metar                skyl2  object       75283          70273          93.3451             11          NaN          NaN           NaN                    NaN
     airport_metar                skyl3  object       75283          75170          99.8499              3          NaN          NaN           NaN                    NaN
     airport_metar                skyl4  object       75283          75283         100.0000              0          NaN          NaN           NaN                    NaN
     airport_metar              wxcodes  object       75283          68151          90.5264             27          NaN          NaN           NaN                    NaN
     airport_metar    ice_accretion_1hr  object       75283          75283         100.0000              0          NaN          NaN           NaN                    NaN
     airport_metar    ice_accretion_3hr  object       75283          75283         100.0000              0          NaN          NaN           NaN                    NaN
     airport_metar    ice_accretion_6hr  object       75283          75283         100.0000              0          NaN          NaN           NaN                    NaN
     airport_metar       peak_wind_gust  object       75283          75283         100.0000              0          NaN          NaN           NaN                    NaN
     airport_metar       peak_wind_drct  object       75283          75283         100.0000              0          NaN          NaN           NaN                    NaN
     airport_metar       peak_wind_time  object       75283          75283         100.0000              0          NaN          NaN           NaN                    NaN
     airport_metar                 feel  object       75283             34           0.0452            716    40.710000   110.530000     74.704453                    0.0
     airport_metar                metar  object       75283              0           0.0000          75274          NaN          NaN           NaN                    NaN
     airport_metar            snowdepth  object       75283          75283         100.0000              0          NaN          NaN           NaN                    NaN
```

## Traceability
Each parsed record retains its original raw file and one-based record position.

## Cleaning Status
No raw data was modified during profiling.

## Cleaning Results

```
            source  raw_rows  clean_rows  rejected_rows  rejected_values  fully_missing_columns  remaining_missing_values
       air_quality     38448       38448              0                0                      0                         0
historical_weather     38448       38448              0                0                      0                         0
     airport_metar     75283       75283              0               10                     10                   1278344
```

Missing observations were not interpolated. Suspicious weather values were replaced with null and recorded separately. Rejected rows are preserved with reasons. Fully missing columns remain in the cleaned source for audit purposes.

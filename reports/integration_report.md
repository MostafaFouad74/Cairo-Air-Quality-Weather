# Integration Report

Exact integration keys: station_id and timestamp_utc.

METAR reports are matched to the nearest hourly timestamp within 30 minutes for the same station.

The requested station ID is used instead of matching model grid coordinates exactly.

Station metadata is joined by exact station ID. Fuzzy matching is not necessary.

A METAR report may be reused when equally close to more than one hourly timestamp.

Unused METAR reports are preserved separately.

```
                           stage                          cardinality  left_rows  right_rows  output_rows  matched_left  matched_right  left_only  right_only
Air Quality + Historical Weather                           one-to-one      38448       38448        38448         38448          38448          0           0
  Hourly Dataset + Airport METAR nearest; at most one report per hour      38448       75283        38448         38228          38207        220       37076
                Station Metadata                          many-to-one      38448           1        38448         38448              1          0           0
```


# Daylight Saving Time Handling

All primary source timestamps were collected in UTC.

Local Cairo timestamps were derived using Africa/Cairo
and the IANA timezone database.

Detected DST transitions: 8

Missing local clock hours: 4

Repeated local clock hours: 4

Rows sharing repeated local timestamps: 8

Hourly records with UTC+3 offset: 17972

Rows removed because of DST: 0

UTC timestamps remain the unique integration key.
Skipped local clock hours are not fabricated.
Repeated local hours are distinguished by their UTC timestamps.

Detailed transitions are saved in dst_transition_log.csv.

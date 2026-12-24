# Project Scheduling Plan

## Offline Reproduction

Run the offline pipeline weekly to verify data integrity
and reproduce the final outputs.

Example Linux cron schedule in UTC:

    CRON_TZ=UTC
    0 6 * * 1 cd /absolute/path/to/project && python src/pipeline.py >> logs/scheduler.log 2>&1

The pipeline disables network connections and records
the execution status of every stage.

## Future Data Refresh

Perform a monthly refresh after confirming the latest
common data availability.

Create a separate dated release with new raw snapshots
and a new manifest. Do not overwrite existing raw data
or create overlapping download windows within the same
manifest.

Update the configured date range, collect new snapshots,
validate the results and publish only after validation.

## Retry Plan

- Request timeout: 60 seconds.
- Maximum attempts: 5.
- Exponential backoff starts at 2 seconds.
- Respect HTTP 429 Retry-After values.
- Wait at least one second between requests.
- Stop and log errors after the final failed attempt.
- Investigate and retry unsuccessful jobs.
- Publish only when all validation checks pass.

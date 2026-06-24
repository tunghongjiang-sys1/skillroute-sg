# Data integrity and trust

## Source coverage

`data/datasets.json` records the workbook sheets used and row counts. The build pipeline keeps original framework codes, framework titles, canonical skill IDs, proficiency levels, current/retired status, sector/category metadata and update dates.

A role identity is based on sector, track and role name rather than role name alone. Thirty framework roles have no mapped skill requirements; they are retained for browsing but marked `insufficient_data` and excluded from scoring.

## Normalisation

The supplied TSC-to-unique-skill mapping links framework codes to canonical skills. Original titles are preserved as aliases so search and explanations can show both framework and normalised terminology.

## User evidence

Skill suggestions are candidates, not facts. The interface requires confirmation and allows the user to edit proficiency and evidence. CV generation uses only submitted profile fields and experiences.

## Course freshness

Course data is deliberately separated from the jobs-and-skills build because schedules change. `scripts/sync_courses.py` downloads and imports the official directory and course-run datasets. The UI exposes last-sync metadata and uses upcoming runs only. Users are told to verify fees, funding eligibility, syllabus and availability on the official provider page.

## Privacy

All user data can be exported as JSON or deleted from the Privacy screen. The default app has no telemetry, advertising identifiers or external model calls.

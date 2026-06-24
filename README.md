# SkillRoute SG

SkillRoute SG is a local-first, explainable jobs-and-skills navigator built from the supplied SkillsFuture datasets. It turns school, work, volunteering, hobby and project experience into a confirmed skills profile; matches that profile to roles; identifies proficiency gaps; recommends courses or official course searches; and creates practical learning actions.

## Included features

- Evidence-based skill extraction and manual confirmation
- Explainable role matching across 2,030 roles
- Role details, responsibilities, key tasks and adjacent careers
- Proficiency-aware skill-gap analysis
- Course recommendations with exact/inferred labels and official-search fallback
- Milestone learning plans with practice projects and portfolio evidence
- Editable CV and cover-letter drafting without invented experience
- Application tracker
- Interview questions and answer feedback
- Job-scam warning checker
- Daily next-action dashboard
- User-data export and deletion
- Keyboard, screen-reader, contrast and text-size controls
- OpenAPI documentation at `/docs`

The bundled SQLite database contains 44,527 role-skill requirements, 40,373 role tasks, 2,332 normalised skills, 12,470 framework skill codes and 150,264 knowledge/ability items.

## Run locally

Python 3.11 or newer is recommended.

### macOS / Linux

```bash
./start.sh
```

### Windows

```bat
start.bat
```

Then open `http://127.0.0.1:8000`.

The app now binds to `0.0.0.0` by default, so other devices on the same network can open it at:

```text
http://YOUR_COMPUTER_IP:8000
```

For example, on macOS you can find the IP with `ipconfig getifaddr en0`. To put SkillRoute on the public internet for everyone, deploy the same app with Docker or a Python host and point a domain to it. Use HTTPS and set `COOKIE_SECURE=1` for production sign-in cookies.

Manual setup:

```bash
python -m venv .venv
# macOS/Linux: source .venv/bin/activate
# Windows: .venv\Scripts\activate
python -m pip install -r requirements.txt
python run.py
```

## Run with Docker

```bash
docker compose up --build
```

The compose file mounts `./data` so profiles, saved plans and applications persist.

## Add the current course catalogue

The app works immediately with official MySkillsFuture skill-specific search links. To populate local course cards and upcoming course runs, run:

```bash
python scripts/sync_courses.py
```

An optional data.gov.sg API key can be passed with `--api-key`. Already-downloaded files can also be imported:

```bash
python scripts/sync_courses.py \
  --directory-file /path/to/course-directory.xlsx \
  --runs-file /path/to/course-runs.xlsx
```

Course text matches are labelled **inferred** in the interface. Users should check the current syllabus, fee, eligibility and schedule before enrolling.

## Rebuild the jobs-and-skills database

The ready-to-run database is included. To regenerate it from the three original workbooks:

```bash
python scripts/build_database.py \
  --framework /path/to/jobsandskills-skillsfuture-skills-framework-dataset.xlsx \
  --mapping /path/to/jobsandskills-skillsfuture-tsc-to-unique-skills-mapping.xlsx \
  --unique-skills /path/to/jobsandskills-skillsfuture-unique-skills-list.xlsx
```

No spreadsheet library is required; `scripts/xlsx_reader.py` reads XLSX Open XML directly.

## Test

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

The tests copy the bundled database to a temporary directory, so test data never modifies the packaged database.

## Project layout

```text
app/
  api/          One API file per product area
  services/     Matching, skills, courses, planning, CV, safety and interview logic
  static/
    css/         Split design-system and component styles
    js/          One JavaScript module per screen/feature
  main.py       FastAPI application and SPA hosting
scripts/        Database build, course sync and user-data reset commands
data/           Bundled SQLite database and data manifest
docs/           Architecture, matching and data-integrity notes
tests/          API and service smoke tests
run.py          Local application entry point
```

## Important product rules

- Match scores are deterministic; the language layer does not secretly set them.
- Unentered skills are described as “not evidenced,” not as impossible or absent.
- Extracted skills must be confirmed by the user before saving.
- CV output uses only information the user supplied.
- A course is not proof of competence and does not guarantee a job.
- Roles with no mapped skills are shown as insufficient-data roles and are not scored.
- No profile data is sent to an external AI service by this codebase.

See `docs/ARCHITECTURE.md`, `docs/MATCHING.md` and `docs/DATA_INTEGRITY.md` for implementation details.

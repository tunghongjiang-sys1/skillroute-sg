# Architecture

## Runtime

SkillRoute SG is a FastAPI application serving a dependency-free JavaScript single-page interface. SQLite stores both the read-mostly SkillsFuture framework and the user's local profile, saved roles, plans and applications.

```text
Browser ES modules
       |
       | JSON over /api
       v
FastAPI routers
       |
       v
Domain services --------> deterministic explanations
       |
       v
Repository / SQLite ----> FTS5 role, skill, task and course search
```

## Backend boundaries

- `api/system.py`: health, metadata, filters and dashboard
- `api/skills.py`: framework search and experience-to-skill suggestions
- `api/profile.py`: profile and confirmed skill evidence
- `api/roles.py`: role search, matching, details, gaps and adjacent roles
- `api/journey.py`: courses and learning plans
- `api/applications.py`: application tracker
- `api/tools.py`: CV, interview practice and scam checking
- `api/privacy.py`: export and delete controls

Business logic stays in `services/`; routers validate input and translate missing records into HTTP errors. SQL and persistence stay in `repository.py`.

## Frontend boundaries

Each product area has one ES module. `main.js` boots the app, loads shared state and switches screens. Modules communicate through the API wrapper and a small `skillroute:state` browser event rather than a framework dependency.

## Local-first privacy

The default deployment stores data in `data/skillroute.db`. No analytics or external AI SDK is included. Course search links open the official portal only when the user chooses them.

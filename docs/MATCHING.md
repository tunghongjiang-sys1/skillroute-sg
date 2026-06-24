# Matching and recommendation logic

## Role match

For every mapped skill required by a role, the service calculates level coverage:

```text
coverage = min(user_level / required_level, 1)
```

The requirement weight increases modestly for higher required proficiency, emerging skills and CASL skills. The displayed score combines:

```text
84% weighted requirement coverage
16% relevance of the user's confirmed skills to the role
```

This prevents a large profile from automatically outranking a small but well-aligned profile. A missing profile entry is labelled “not evidenced.”

The response includes matched skills, partial matches, priority gaps, explanatory sentences and score components so the UI does not have to invent a rationale.

## Adjacent roles

Adjacent roles use weighted overlap between role-skill sets, with a small bonus for roles in the same track or sector. The response explains shared skills and likely additional requirements.

## Gap priority

A gap is based on the required level minus the evidenced user level. Priority also reflects whether the framework marks the skill as emerging or CASL. The result is capped and ordered so plans focus on a few high-value actions rather than an overwhelming list.

## Course matching

When course data is synced, FTS5 searches course title, provider, description and skills text. Ranking combines term coverage, title matches, delivery preference and upcoming runs. Since public directory text may not contain an exact framework identifier, text-derived links are explicitly labelled `inferred`.

When no local course record passes the threshold, the service returns an official MySkillsFuture search card for that exact skill. It never fabricates a course title, fee, date or provider.

## Learning plan

Plans distribute the highest-priority gaps across the selected number of weeks. Every milestone has four parts:

1. learn through a current course or focused resource;
2. practise with a small task;
3. create portfolio evidence;
4. reassess the skill with evidence.

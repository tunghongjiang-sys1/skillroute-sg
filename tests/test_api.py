from __future__ import annotations

from fastapi.testclient import TestClient  # noqa: E402
from app.main import app  # noqa: E402


def test_full_user_journey() -> None:
    with TestClient(app) as client:
        health = client.get("/api/health")
        assert health.status_code == 200
        assert health.json()["database"]["roles"] == 2030

        extraction = client.post(
            "/api/skills/extract",
            json={
                "text": "I organised a school event, coordinated volunteers, managed a budget and built a spreadsheet dashboard.",
                "limit": 8,
            },
        )
        assert extraction.status_code == 200
        suggestions = extraction.json()["suggestions"]

        if suggestions:
            selected = [
                {"skill_id": item["skill_id"], "level": 2, "evidence": "School project"}
                for item in suggestions[:4]
            ]
        else:
            skill = client.get("/api/skills?q=data&limit=1").json()[0]
            selected = [{"skill_id": skill["id"], "level": 2, "evidence": "School project"}]

        assert client.put(
            "/api/profile",
            json={"name": "Demo User", "bio": "Student project builder", "preferences": {}},
        ).status_code == 200
        assert client.put("/api/profile/skills", json={"skills": selected}).status_code == 200

        match_response = client.post("/api/matches", json={"skills": selected, "limit": 5})
        assert match_response.status_code == 200
        matches = match_response.json()["results"]
        assert matches
        role_id = matches[0]["id"]

        assert client.get(f"/api/roles/{role_id}").status_code == 200
        assert client.get(f"/api/roles/{role_id}/adjacent?limit=3").status_code == 200

        gaps = client.post("/api/gaps", json={"role_id": role_id, "skills": selected})
        assert gaps.status_code == 200
        assert "gaps" in gaps.json()

        courses = client.post(
            "/api/courses/recommend", json={"role_id": role_id, "skills": selected}
        )
        assert courses.status_code == 200
        assert "recommendations" in courses.json()

        plan = client.post(
            "/api/plans/generate",
            json={
                "role_id": role_id,
                "skills": selected,
                "preferences": {"weeks": 8, "hours_per_week": 4},
            },
        )
        assert plan.status_code == 200
        assert plan.json()["milestones"]

        cv = client.post(
            "/api/cv/generate",
            json={
                "full_name": "Demo User",
                "target_role_id": role_id,
                "experiences": [
                    {
                        "title": "School event",
                        "organisation": "School",
                        "context": "Volunteering",
                        "description": "Coordinated volunteers and budget.",
                    }
                ],
                "skills": selected,
            },
        )
        assert cv.status_code == 200
        assert cv.json()["markdown"].startswith("# Demo User")

        scam = client.post(
            "/api/scam/check",
            json={"text": "A recruiter asks for an upfront payment and a bank password."},
        )
        assert scam.status_code == 200
        assert scam.json()["risk"] in {"Medium", "High"}

        assert client.get("/").status_code == 200
        assert client.delete("/api/privacy/data").status_code == 204

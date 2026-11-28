"""Phase 7 tests for real community challenges, goals, achievements & analytics isolation."""

from datetime import datetime, timezone


def _register_and_auth(client, name: str, email: str) -> dict:
    res = client.post(
        "/api/v1/auth/register",
        json={"full_name": name, "email": email, "password": "Password123!"},
    )
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_fresh_user_analytics_has_zero_fabricated_participation_or_savings(client) -> None:
    headers = _register_and_auth(client, "Fresh User", "fresh.community@example.com")
    overview = client.get("/api/v1/community/overview", headers=headers)
    assert overview.status_code == 200
    data = overview.json()

    assert len(data["challenges"]) == 5
    # Zero fake cohort inflation: before anyone joins, every participant_count is genuinely 0
    assert all(c["participant_count"] == 0 for c in data["challenges"])
    assert data["summary"]["completed_actions_total"] == 0
    assert data["summary"]["challenges_joined"] == 0
    assert data["summary"]["community_participants_total"] == 0
    assert data["summary"]["total_verified_co2_saved_kg"] == 0.0
    assert all(not badge["unlocked"] for badge in data["achievements"])
    assert "do not represent direct changes in neighborhood ambient aqi" in data["honesty_note"].lower()


def test_challenge_joining_progress_achievements_and_real_cohort_counts(client) -> None:
    headers_a = _register_and_auth(client, "Cohort A", "cohorta@example.com")
    headers_b = _register_and_auth(client, "Cohort B", "cohortb@example.com")

    # User A joins short-trip walking/cycling challenge -> participant_count == 1
    join_a = client.post("/api/v1/community/challenges/chal_walk_cycle/join", headers=headers_a)
    assert join_a.status_code == 200
    assert join_a.json()["joined"] is True
    assert join_a.json()["participant_count"] == 1

    # User B joins same challenge -> real participant_count increments to 2
    join_b = client.post("/api/v1/community/challenges/chal_walk_cycle/join", headers=headers_b)
    assert join_b.status_code == 200
    assert join_b.json()["participant_count"] == 2

    # User A logs +4 trips -> completes challenge (4/4 = 100%) & records log (4 * 0.77 = 3.08 kg)
    prog_a = client.post(
        "/api/v1/community/challenges/chal_walk_cycle/progress",
        headers=headers_a,
        json={"increment": 4, "note": "Walked instead of driving to market"},
    )
    assert prog_a.status_code == 200
    assert prog_a.json()["progress_count"] == 4
    assert prog_a.json()["progress_pct"] == 100
    assert prog_a.json()["completed"] is True

    # User B leaves challenge -> count returns accurately to 1
    leave_b = client.post("/api/v1/community/challenges/chal_walk_cycle/leave", headers=headers_b)
    assert leave_b.status_code == 200
    assert leave_b.json()["joined"] is False
    assert leave_b.json()["participant_count"] == 1

    # Verify achievement unlocks for User A vs locked state for User B
    ov_a = client.get("/api/v1/community/overview", headers=headers_a).json()
    badges_a = {b["id"]: b for b in ov_a["achievements"]}
    assert badges_a["first_clean_step"]["unlocked"] is True
    assert badges_a["community_challenger"]["unlocked"] is True
    assert badges_a["challenge_finisher"]["unlocked"] is True
    assert badges_a["carbon_saver_10kg"]["unlocked"] is False
    assert ov_a["summary"]["co2_from_logs_kg"] == 3.08
    assert len(ov_a["activity_history"]) == 1

    ov_b = client.get("/api/v1/community/overview", headers=headers_b).json()
    assert ov_b["summary"]["challenges_joined"] == 0
    assert ov_b["summary"]["co2_from_logs_kg"] == 0.0


def test_goals_analytics_charts_recommendation_history_and_isolation(client, test_db) -> None:
    headers_a = _register_and_auth(client, "Analytics A", "ana_a@example.com")
    headers_b = _register_and_auth(client, "Analytics B", "ana_b@example.com")

    # Seed a persisted My Plan record for User A with 1 completed CO2-saving action (2.4 kg)
    now = datetime.now(timezone.utc)
    today_str = now.strftime("%Y-%m-%d")
    user_a = test_db["users"].find_one({"email": "ana_a@example.com"})
    uid_a = str(user_a["_id"])
    test_db["action_plans"].insert_one(
        {
            "id": "plan_real_1",
            "user_id": uid_a,
            "plan_date": today_str,
            "location_key": "28.55_77.20_south_delhi",
            "location_name": "South Delhi · Hauz Khas",
            "plan_summary": "Daily plan summary",
            "ai_provider_status": "fallback_deterministic",
            "data_freshness": {"status": "live", "label": "Live (5m ago)", "is_stale": False},
            "supporting_environmental_info": {"aqi_value": 142, "aqi_category": "Unhealthy for Sensitive Groups"},
            "context_highlights": [],
            "recommendations": [
                {
                    "id": "act_done_1",
                    "rule_id": "transport_shift_mode_co2_reduction",
                    "title": "Shift 2 trips to Metro",
                    "category": "transportation",
                    "priority": "high",
                    "priority_score": 82,
                    "time_slot": "morning",
                    "activity_group": "travel",
                    "description": "Use metro.",
                    "reasoning": "Lower emissions.",
                    "instructions": ["Take metro."],
                    "expected_benefit": "2.4 kg CO2e saved.",
                    "relevant_context": [],
                    "supporting_environmental_info": {"aqi_value": 142, "aqi_category": "Unhealthy for Sensitive Groups"},
                    "data_freshness": {"status": "live", "label": "Live", "is_stale": False},
                    "estimated_minutes": 15,
                    "estimated_co2_saved_kg": 2.4,
                    "status": "completed",
                    "completed_at": now,
                }
            ],
            "completion_summary": {"total": 1, "completed": 1, "skipped": 0, "pending": 0, "completion_rate_pct": 100},
            "generated_at": now,
            "updated_at": now,
        }
    )

    # Create & complete a personal goal for User A
    goal_resp = client.post(
        "/api/v1/community/goals",
        headers=headers_a,
        json={"title": "Keep AC off after dusk", "category": "energy_saving", "target_value": 4, "unit": "evenings"},
    )
    assert goal_resp.status_code == 201
    goal_id = goal_resp.json()["id"]

    # Cross-user isolation on Goal PATCH and DELETE -> 403 Forbidden
    assert client.patch(f"/api/v1/community/goals/{goal_id}", headers=headers_b, json={"increment": 2}).status_code == 403
    assert client.delete(f"/api/v1/community/goals/{goal_id}", headers=headers_b).status_code == 403

    prog_goal = client.patch(
        f"/api/v1/community/goals/{goal_id}",
        headers=headers_a,
        json={"increment": 4},
    )
    assert prog_goal.status_code == 200
    assert prog_goal.json()["completed"] is True
    assert prog_goal.json()["progress_pct"] == 100

    # Log 7 units of electricity conservation (7 * 1.30 = 9.10 kg) -> total = 2.4 + 9.1 = 11.5 kg (>= 10 kg milestone!)
    log_resp = client.post(
        "/api/v1/community/logs",
        headers=headers_a,
        json={"activity_type": "energy_saving", "title": "Off-peak laundry & AC setback", "units": 7},
    )
    assert log_resp.status_code == 201

    ov = client.get("/api/v1/community/overview", headers=headers_a).json()
    summary = ov["summary"]
    assert summary["completed_actions_total"] == 1
    assert summary["action_completion_rate_pct"] == 100
    assert summary["goals_total"] == 1
    assert summary["goals_completed"] == 1
    assert summary["co2_from_actions_kg"] == 2.4
    assert summary["co2_from_logs_kg"] == 9.1
    assert summary["total_verified_co2_saved_kg"] == 11.5

    badges = {b["id"]: b for b in ov["achievements"]}
    assert badges["goal_keeper"]["unlocked"] is True
    assert badges["carbon_saver_10kg"]["unlocked"] is True

    # Weekly & Monthly analytics buckets reflect today's exact real sums
    assert len(ov["weekly_progress"]) == 7
    assert ov["weekly_progress"][-1]["completed_actions"] == 1
    assert ov["weekly_progress"][-1]["activity_checkins"] == 1
    assert ov["weekly_progress"][-1]["co2_saved_kg"] == 11.5

    assert len(ov["monthly_progress"]) == 4
    assert ov["monthly_progress"][-1]["label"] == "This Wk"
    assert ov["monthly_progress"][-1]["co2_saved_kg"] == 11.5
    assert len(ov["recommendation_history"]) == 1

    # Delete goal succeeds cleanly for owner
    assert client.delete(f"/api/v1/community/goals/{goal_id}", headers=headers_a).status_code == 204
    assert client.get("/api/v1/community/goals", headers=headers_a).json() == []

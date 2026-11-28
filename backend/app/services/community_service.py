"""Community challenges, goal management, activity logs, achievements & honest analytics."""

import uuid
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional

from fastapi import status
from pymongo import DESCENDING
from pymongo.database import Database

from app.core.exceptions import AervanaException
from app.models.community import (
    AchievementBadgeItem,
    AnalyticsSummaryTotals,
    AnalyticsTimeBucket,
    ChallengeItemResponse,
    CommunityAnalyticsOverviewResponse,
    GoalCategory,
    RecommendationHistorySummaryItem,
    SustainabilityLogCreateRequest,
    SustainabilityLogItem,
    UserGoalCreateRequest,
    UserGoalItem,
    UserGoalProgressRequest,
)

# Grounded per-unit CO2e estimates matching DEFRA / US EPA & IEA methodology (never ambient AQI claims)
ACTIVITY_CO2_PER_UNIT: Dict[str, float] = {
    "active_travel": 0.77,      # ~4 km short trip shifted from petrol car (0.192 kg/km) -> walking/cycling
    "low_carbon_commute": 1.54, # ~8 km avoided unnecessary solo car loop (0.192 kg/km)
    "energy_saving": 1.30,      # ~3 kWh avoidable electricity conservation * 0.433 kg/kWh grid avg
    "zero_waste": 0.35,         # Conservative reusable bag/bottle lifecycle estimate
    "daily_habits": 0.50,       # Conservative household eco-action baseline
}

CHALLENGE_CATALOG = [
    {
        "id": "chal_walk_cycle",
        "slug": "walk-cycle-short-trips",
        "title": "Walk or cycle for short trips",
        "description": "Replace short neighborhood car or motorbike trips under 4 km with walking or cycling.",
        "category": "active_travel",
        "category_label": "Active Travel",
        "unit": "short trips",
        "target_count": 4,
        "co2_per_unit_kg": ACTIVITY_CO2_PER_UNIT["active_travel"],
    },
    {
        "id": "chal_reduce_vehicle",
        "slug": "reduce-unnecessary-vehicle-journeys",
        "title": "Reduce unnecessary vehicle journeys",
        "description": "Bundle errands into one trip or swap solo car runs for transit and shared rides.",
        "category": "low_carbon_commute",
        "category_label": "Low-Carbon Travel",
        "unit": "trips avoided",
        "target_count": 3,
        "co2_per_unit_kg": ACTIVITY_CO2_PER_UNIT["low_carbon_commute"],
    },
    {
        "id": "chal_reduce_electricity",
        "slug": "reduce-avoidable-electricity",
        "title": "Reduce avoidable electricity consumption",
        "description": "Turn off standby strips overnight, raise cooling thermostats 1–2°C, and shift heavy loads.",
        "category": "energy_saving",
        "category_label": "Home Energy",
        "unit": "check-ins",
        "target_count": 5,
        "co2_per_unit_kg": ACTIVITY_CO2_PER_UNIT["energy_saving"],
    },
    {
        "id": "chal_reusable_products",
        "slug": "adopt-reusable-products",
        "title": "Adopt reusable products",
        "description": "Carry refillable bottles, food containers, and cloth shopping bags across daily errands.",
        "category": "zero_waste",
        "category_label": "Reusable Living",
        "unit": "days",
        "target_count": 5,
        "co2_per_unit_kg": ACTIVITY_CO2_PER_UNIT["zero_waste"],
    },
    {
        "id": "chal_sustainable_actions",
        "slug": "complete-sustainable-daily-actions",
        "title": "Complete sustainable daily actions",
        "description": "Check off clean-air, exhaust-control, and sustainability recommendations in My Plan.",
        "category": "daily_habits",
        "category_label": "Daily Habits",
        "unit": "actions",
        "target_count": 6,
        "co2_per_unit_kg": ACTIVITY_CO2_PER_UNIT["daily_habits"],
    },
]

_CHALLENGE_BY_ID = {c["id"]: c for c in CHALLENGE_CATALOG}


def ensure_challenges_seeded(db: Database) -> None:
    """Idempotently persist challenge catalog definitions without repeated per-read writes."""
    if db["community_challenges"].count_documents({}) >= len(CHALLENGE_CATALOG):
        return
    for chal in CHALLENGE_CATALOG:
        db["community_challenges"].update_one(
            {"slug": chal["slug"]},
            {"$set": chal},
            upsert=True,
        )


def _get_challenge_definition(db: Database, challenge_id: str) -> dict:
    ensure_challenges_seeded(db)
    doc = db["community_challenges"].find_one({"id": challenge_id}) or _CHALLENGE_BY_ID.get(challenge_id)
    if doc is None:
        raise AervanaException(
            code="CHALLENGE_NOT_FOUND",
            message="Requested community challenge could not be found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    return doc


def list_challenges_for_user(db: Database, user_id: str) -> List[ChallengeItemResponse]:
    """Return catalog challenges enriched with ACTUAL participant counts and user progress."""
    ensure_challenges_seeded(db)
    user_parts = {
        p["challenge_id"]: p
        for p in db["challenge_participations"].find({"user_id": user_id})
    }
    participant_counts = {
        row["_id"]: int(row["count"])
        for row in db["challenge_participations"].aggregate(
            [{"$group": {"_id": "$challenge_id", "count": {"$sum": 1}}}]
        )
    }

    items: List[ChallengeItemResponse] = []
    for chal in CHALLENGE_CATALOG:
        c_id = chal["id"]
        real_count = participant_counts.get(c_id, 0)
        part = user_parts.get(c_id)
        prog = int(part.get("progress_count", 0)) if part else 0
        target = int(chal["target_count"])
        pct = min(100, round((prog / target) * 100)) if target > 0 else 0
        items.append(
            ChallengeItemResponse(
                id=c_id,
                slug=chal["slug"],
                title=chal["title"],
                description=chal["description"],
                category=chal["category"],
                category_label=chal["category_label"],
                unit=chal["unit"],
                target_count=target,
                co2_per_unit_kg=chal["co2_per_unit_kg"],
                participant_count=real_count,
                joined=part is not None,
                progress_count=prog,
                progress_pct=pct,
                completed=bool(part and prog >= target),
                joined_at=part.get("joined_at") if part else None,
            )
        )
    return items


def join_challenge(db: Database, user_id: str, challenge_id: str) -> ChallengeItemResponse:
    _get_challenge_definition(db, challenge_id)
    now = datetime.now(timezone.utc)
    existing = db["challenge_participations"].find_one(
        {"user_id": user_id, "challenge_id": challenge_id}
    )
    if existing is None:
        db["challenge_participations"].insert_one(
            {
                "id": f"part_{uuid.uuid4().hex[:10]}",
                "user_id": user_id,
                "challenge_id": challenge_id,
                "progress_count": 0,
                "completed": False,
                "joined_at": now,
                "updated_at": now,
            }
        )
    return next(c for c in list_challenges_for_user(db, user_id) if c.id == challenge_id)


def leave_challenge(db: Database, user_id: str, challenge_id: str) -> ChallengeItemResponse:
    _get_challenge_definition(db, challenge_id)
    db["challenge_participations"].delete_one({"user_id": user_id, "challenge_id": challenge_id})
    return next(c for c in list_challenges_for_user(db, user_id) if c.id == challenge_id)


def record_challenge_progress(
    *,
    db: Database,
    user_id: str,
    challenge_id: str,
    increment: int = 1,
    note: Optional[str] = None,
) -> ChallengeItemResponse:
    chal = _get_challenge_definition(db, challenge_id)
    now = datetime.now(timezone.utc)
    part = db["challenge_participations"].find_one(
        {"user_id": user_id, "challenge_id": challenge_id}
    )
    if part is None:
        join_challenge(db, user_id, challenge_id)
        part = db["challenge_participations"].find_one(
            {"user_id": user_id, "challenge_id": challenge_id}
        )

    new_prog = int((part or {}).get("progress_count", 0)) + increment
    is_done = new_prog >= int(chal["target_count"])
    db["challenge_participations"].update_one(
        {"user_id": user_id, "challenge_id": challenge_id},
        {
            "$set": {
                "progress_count": new_prog,
                "completed": is_done,
                "updated_at": now,
            }
        },
    )

    co2 = round(increment * float(chal["co2_per_unit_kg"]), 2)
    db["sustainability_logs"].insert_one(
        {
            "id": f"log_{uuid.uuid4().hex[:10]}",
            "user_id": user_id,
            "activity_type": chal["category"],
            "title": f"{chal['title']} (+{increment} {chal['unit']})",
            "units": increment,
            "co2_saved_kg": co2,
            "note": note,
            "date": now.strftime("%Y-%m-%d"),
            "created_at": now,
        }
    )
    return next(c for c in list_challenges_for_user(db, user_id) if c.id == challenge_id)


def create_sustainability_log(
    *,
    db: Database,
    user_id: str,
    payload: SustainabilityLogCreateRequest,
) -> SustainabilityLogItem:
    now = datetime.now(timezone.utc)
    per_unit = ACTIVITY_CO2_PER_UNIT.get(payload.activity_type, 0.50)
    co2 = round(payload.units * per_unit, 2)
    doc = {
        "id": f"log_{uuid.uuid4().hex[:10]}",
        "user_id": user_id,
        "activity_type": payload.activity_type,
        "title": payload.title,
        "units": payload.units,
        "co2_saved_kg": co2,
        "note": payload.note,
        "date": now.strftime("%Y-%m-%d"),
        "created_at": now,
    }
    db["sustainability_logs"].insert_one(doc)
    return SustainabilityLogItem(**doc)


def _serialize_goal(doc: dict) -> UserGoalItem:
    target = max(1, int(doc["target_value"]))
    current = max(0, int(doc["current_value"]))
    return UserGoalItem(
        id=str(doc.get("id") or doc["_id"]),
        user_id=str(doc["user_id"]),
        title=str(doc["title"]),
        category=doc["category"],
        target_value=target,
        current_value=current,
        unit=str(doc["unit"]),
        progress_pct=min(100, round((current / target) * 100)),
        completed=current >= target,
        created_at=doc["created_at"],
        updated_at=doc["updated_at"],
    )


def _get_owned_goal(db: Database, user_id: str, goal_id: str) -> dict:
    doc = db["user_goals"].find_one({"id": goal_id})
    if doc is None:
        raise AervanaException(
            code="GOAL_NOT_FOUND",
            message="Requested personal sustainability goal could not be found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    if str(doc.get("user_id")) != user_id:
        raise AervanaException(
            code="FORBIDDEN_RESOURCE_ACCESS",
            message="You do not have permission to access another user's goal.",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    return doc


def create_user_goal(db: Database, user_id: str, payload: UserGoalCreateRequest) -> UserGoalItem:
    now = datetime.now(timezone.utc)
    doc = {
        "id": f"goal_{uuid.uuid4().hex[:10]}",
        "user_id": user_id,
        "title": payload.title,
        "category": payload.category,
        "target_value": payload.target_value,
        "current_value": 0,
        "unit": payload.unit,
        "created_at": now,
        "updated_at": now,
    }
    db["user_goals"].insert_one(doc)
    return _serialize_goal(doc)


def list_user_goals(db: Database, user_id: str) -> List[UserGoalItem]:
    cursor = db["user_goals"].find({"user_id": user_id}).sort("created_at", DESCENDING).limit(25)
    return [_serialize_goal(doc) for doc in cursor]


def update_user_goal_progress(
    *,
    db: Database,
    user_id: str,
    goal_id: str,
    payload: UserGoalProgressRequest,
) -> UserGoalItem:
    doc = _get_owned_goal(db, user_id, goal_id)
    now = datetime.now(timezone.utc)
    cur = int(doc.get("current_value", 0))
    if payload.current_value is not None:
        cur = payload.current_value
    elif payload.increment is not None:
        cur += payload.increment

    db["user_goals"].update_one(
        {"id": goal_id, "user_id": user_id},
        {"$set": {"current_value": cur, "updated_at": now}},
    )
    doc["current_value"] = cur
    doc["updated_at"] = now
    return _serialize_goal(doc)


def delete_user_goal(db: Database, user_id: str, goal_id: str) -> None:
    _get_owned_goal(db, user_id, goal_id)
    db["user_goals"].delete_one({"id": goal_id, "user_id": user_id})


def _evaluate_achievements(
    *,
    completed_actions: int,
    logs_count: int,
    challenges_joined: int,
    challenges_completed: int,
    goals_completed: int,
    total_co2_kg: float,
) -> List[AchievementBadgeItem]:
    """Deterministically unlock achievement badges solely from real stored progress."""
    activity_total = completed_actions + logs_count
    return [
        AchievementBadgeItem(
            id="first_clean_step",
            title="First Clean Step",
            description="Completed your first My Plan action or sustainability activity check-in.",
            criteria="1+ completed action or activity log",
            unlocked=activity_total >= 1,
            progress_label=f"{min(1, activity_total)} / 1",
        ),
        AchievementBadgeItem(
            id="community_challenger",
            title="Community Challenger",
            description="Joined a real sustainability challenge cohort.",
            criteria="1+ joined challenge",
            unlocked=challenges_joined >= 1,
            progress_label=f"{min(1, challenges_joined)} / 1",
        ),
        AchievementBadgeItem(
            id="challenge_finisher",
            title="Challenge Finisher",
            description="Reached 100% completion on a joined sustainability challenge.",
            criteria="1+ challenge completed",
            unlocked=challenges_completed >= 1,
            progress_label=f"{min(1, challenges_completed)} / 1",
        ),
        AchievementBadgeItem(
            id="goal_keeper",
            title="Goal Keeper",
            description="Met your personal sustainability target.",
            criteria="1+ personal goal completed",
            unlocked=goals_completed >= 1,
            progress_label=f"{min(1, goals_completed)} / 1",
        ),
        AchievementBadgeItem(
            id="carbon_saver_10kg",
            title="10 kg CO₂e Milestone",
            description="Accumulated 10.0 kg estimated CO₂e savings from logged habits & plan actions.",
            criteria="10.0+ kg verified CO₂e avoided",
            unlocked=total_co2_kg >= 10.0,
            progress_label=f"{round(total_co2_kg, 1)} / 10.0 kg",
        ),
    ]


def build_community_analytics_overview(
    db: Database,
    user_id: str,
) -> CommunityAnalyticsOverviewResponse:
    """Aggregate real challenges, goals, action plan completion, logs & CO2e charts."""
    challenges = list_challenges_for_user(db, user_id)
    goals = list_user_goals(db, user_id)

    plans = list(db["action_plans"].find({"user_id": user_id}).sort("plan_date", DESCENDING).limit(30))
    logs = list(db["sustainability_logs"].find({"user_id": user_id}).sort("created_at", DESCENDING).limit(60))
    sims_count = db["impact_simulations"].count_documents({"user_id": user_id})

    # Real cross-user participation count across all challenges (0 if empty, never fabricated)
    ensure_challenges_seeded(db)
    total_community_joins = db["challenge_participations"].count_documents({})

    completed_actions_total = 0
    total_plan_actions = 0
    co2_from_actions = 0.0
    actions_by_date: Dict[str, int] = {}
    action_co2_by_date: Dict[str, float] = {}
    rec_history: List[RecommendationHistorySummaryItem] = []

    for plan in plans:
        p_date = str(plan.get("plan_date", ""))
        recs = plan.get("recommendations", [])
        done_in_plan = 0
        for rec in recs:
            total_plan_actions += 1
            if rec.get("status") == "completed":
                done_in_plan += 1
                completed_actions_total += 1
                co2_val = float(rec.get("estimated_co2_saved_kg") or 0.0)
                co2_from_actions += co2_val
                actions_by_date[p_date] = actions_by_date.get(p_date, 0) + 1
                action_co2_by_date[p_date] = action_co2_by_date.get(p_date, 0.0) + co2_val

        csum = plan.get("completion_summary") or {}
        supp = plan.get("supporting_environmental_info") or {}
        rec_history.append(
            RecommendationHistorySummaryItem(
                id=str(plan.get("id") or plan["_id"]),
                plan_date=p_date,
                location_name=str(plan.get("location_name", "Selected Zone")),
                aqi_value=supp.get("aqi_value"),
                aqi_category=str(supp.get("aqi_category", "Unavailable")),
                completed=int(csum.get("completed", done_in_plan)),
                total=int(csum.get("total", len(recs))),
                completion_rate_pct=int(csum.get("completion_rate_pct", 0)),
            )
        )

    co2_from_logs = 0.0
    logs_by_date: Dict[str, int] = {}
    log_co2_by_date: Dict[str, float] = {}
    activity_items: List[SustainabilityLogItem] = []

    for log_doc in logs:
        l_date = str(log_doc.get("date", ""))
        l_co2 = float(log_doc.get("co2_saved_kg") or 0.0)
        co2_from_logs += l_co2
        logs_by_date[l_date] = logs_by_date.get(l_date, 0) + 1
        log_co2_by_date[l_date] = log_co2_by_date.get(l_date, 0.0) + l_co2
        if len(activity_items) < 20:
            activity_items.append(
                SustainabilityLogItem(
                    id=str(log_doc.get("id") or log_doc["_id"]),
                    activity_type=str(log_doc["activity_type"]),
                    title=str(log_doc["title"]),
                    units=int(log_doc["units"]),
                    co2_saved_kg=round(l_co2, 2),
                    note=log_doc.get("note"),
                    date=l_date,
                    created_at=log_doc["created_at"],
                )
            )

    # Weekly chart series: last 7 calendar UTC dates ascending
    today = datetime.now(timezone.utc).date()
    weekly_series: List[AnalyticsTimeBucket] = []
    for offset in range(6, -1, -1):
        d = today - timedelta(days=offset)
        d_str = d.strftime("%Y-%m-%d")
        weekly_series.append(
            AnalyticsTimeBucket(
                label=d.strftime("%a %d"),
                completed_actions=actions_by_date.get(d_str, 0),
                activity_checkins=logs_by_date.get(d_str, 0),
                co2_saved_kg=round(
                    action_co2_by_date.get(d_str, 0.0) + log_co2_by_date.get(d_str, 0.0), 2
                ),
            )
        )

    # Monthly chart series: 4 rolling 7-day weeks ascending (Week -3 .. This Wk)
    monthly_series: List[AnalyticsTimeBucket] = []
    for week_idx in range(3, -1, -1):
        start_d = today - timedelta(days=(week_idx + 1) * 7 - 1)
        end_d = today - timedelta(days=week_idx * 7)
        w_actions = 0
        w_logs = 0
        w_co2 = 0.0
        for day_i in range(7):
            d_str = (start_d + timedelta(days=day_i)).strftime("%Y-%m-%d")
            w_actions += actions_by_date.get(d_str, 0)
            w_logs += logs_by_date.get(d_str, 0)
            w_co2 += action_co2_by_date.get(d_str, 0.0) + log_co2_by_date.get(d_str, 0.0)
        label = "This Wk" if week_idx == 0 else start_d.strftime("%b %d")
        monthly_series.append(
            AnalyticsTimeBucket(
                label=label,
                completed_actions=w_actions,
                activity_checkins=w_logs,
                co2_saved_kg=round(w_co2, 2),
            )
        )

    joined_count = sum(1 for c in challenges if c.joined)
    challenges_completed = sum(1 for c in challenges if c.completed)
    goals_completed = sum(1 for g in goals if g.completed)
    total_verified_co2 = round(co2_from_actions + co2_from_logs, 2)
    rate_pct = round((completed_actions_total / total_plan_actions) * 100) if total_plan_actions > 0 else 0

    achievements = _evaluate_achievements(
        completed_actions=completed_actions_total,
        logs_count=len(logs),
        challenges_joined=joined_count,
        challenges_completed=challenges_completed,
        goals_completed=goals_completed,
        total_co2_kg=total_verified_co2,
    )

    return CommunityAnalyticsOverviewResponse(
        summary=AnalyticsSummaryTotals(
            completed_actions_total=completed_actions_total,
            total_plan_actions=total_plan_actions,
            action_completion_rate_pct=rate_pct,
            challenges_joined=joined_count,
            challenges_completed=challenges_completed,
            community_participants_total=total_community_joins,
            goals_total=len(goals),
            goals_completed=goals_completed,
            simulator_scenarios_count=sims_count,
            co2_from_actions_kg=round(co2_from_actions, 2),
            co2_from_logs_kg=round(co2_from_logs, 2),
            total_verified_co2_saved_kg=total_verified_co2,
        ),
        challenges=challenges,
        goals=goals,
        achievements=achievements,
        weekly_progress=weekly_series,
        monthly_progress=monthly_series,
        activity_history=activity_items,
        recommendation_history=rec_history[:14],
        honesty_note=(
            "All analytics, progress bars, and participation counts reflect real stored database records only. "
            "Personal CO2e reductions do not represent direct changes in neighborhood ambient AQI."
        ),
    )

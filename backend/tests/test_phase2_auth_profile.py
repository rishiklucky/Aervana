"""Phase 2 tests: registration, login, Argon2id, JWT expiration, logout, profiles, isolation."""

from datetime import timedelta

from app.core.security import create_access_token


def _register_user(client, email: str, full_name: str = "Rishik Test", password: str = "CleanAir2026"):
    return client.post(
        "/api/v1/auth/register",
        json={"full_name": full_name, "email": email, "password": password},
    )


def test_registration_persists_user_hashes_password_and_returns_jwt(client, test_db) -> None:
    res = _register_user(client, "Rishik@Example.com", "Rishik Sharma", "CleanAir2026")
    assert res.status_code == 201
    data = res.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"
    assert data["user"]["email"] == "rishik@example.com"
    assert data["user"]["onboarding_completed"] is False
    assert "password_hash" not in data["user"]

    stored = test_db["users"].find_one({"email": "rishik@example.com"})
    assert stored is not None
    assert stored["password_hash"] != "CleanAir2026"
    assert stored["password_hash"].startswith("$argon2")

    # Starter records created in family_profiles and preferences collections
    user_id = data["user"]["id"]
    assert test_db["family_profiles"].find_one({"user_id": user_id}) is not None
    assert test_db["preferences"].find_one({"user_id": user_id}) is not None


def test_duplicate_registration_is_rejected(client) -> None:
    first = _register_user(client, "dup@example.com")
    assert first.status_code == 201
    second = _register_user(client, "DUP@example.com")
    assert second.status_code == 409
    assert second.json()["error"]["code"] == "EMAIL_ALREADY_EXISTS"


def test_login_success_and_invalid_login_rejection(client) -> None:
    _register_user(client, "login@example.com", "Login User", "StrongPass99")

    ok = client.post(
        "/api/v1/auth/login",
        json={"email": "login@example.com", "password": "StrongPass99"},
    )
    assert ok.status_code == 200
    assert ok.json()["access_token"]

    bad_pw = client.post(
        "/api/v1/auth/login",
        json={"email": "login@example.com", "password": "WrongPassword1"},
    )
    assert bad_pw.status_code == 401
    assert bad_pw.json()["error"]["code"] == "INVALID_CREDENTIALS"

    unknown_email = client.post(
        "/api/v1/auth/login",
        json={"email": "nobody@example.com", "password": "StrongPass99"},
    )
    assert unknown_email.status_code == 401
    assert unknown_email.json()["error"]["code"] == "INVALID_CREDENTIALS"


def test_protected_routes_require_valid_non_expired_token(client, test_settings) -> None:
    unauth = client.get("/api/v1/auth/me")
    assert unauth.status_code == 401
    assert unauth.json()["error"]["code"] == "AUTHENTICATION_REQUIRED"

    reg = _register_user(client, "token@example.com")
    user_id = reg.json()["user"]["id"]

    # Expired token rejected
    expired_token, _, _ = create_access_token(
        user_id,
        test_settings,
        expires_delta=timedelta(seconds=-10),
    )
    expired_res = client.get(
        "/api/v1/profile/me",
        headers={"Authorization": f"Bearer {expired_token}"},
    )
    assert expired_res.status_code == 401
    assert expired_res.json()["error"]["code"] == "INVALID_OR_EXPIRED_TOKEN"

    # Tampered token rejected
    tampered = reg.json()["access_token"] + "tamper"
    tampered_res = client.get(
        "/api/v1/profile/family",
        headers={"Authorization": f"Bearer {tampered}"},
    )
    assert tampered_res.status_code == 401


def test_logout_revokes_token_immediately(client) -> None:
    reg = _register_user(client, "logout@example.com")
    token = reg.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    before_logout = client.get("/api/v1/auth/me", headers=headers)
    assert before_logout.status_code == 200

    logout_res = client.post("/api/v1/auth/logout", headers=headers)
    assert logout_res.status_code == 200

    after_logout = client.get("/api/v1/auth/me", headers=headers)
    assert after_logout.status_code == 401
    assert after_logout.json()["error"]["code"] == "SESSION_REVOKED"


def test_onboarding_family_profile_and_preferences_persistence(client) -> None:
    reg = _register_user(client, "family@example.com", "Family Admin")
    token = reg.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    family_payload = {
        "location": {
            "name": "Gurugram · DLF Phase IV",
            "city": "Gurugram",
            "zone": "DLF Phase IV",
            "country": "India",
        },
        "family_size": 4,
        "age_groups": ["children", "adults", "older_adults"],
        "home_type": "apartment",
        "work_study_routine": "hybrid",
        "daily_commute": {
            "distance_km": 22.5,
            "days_per_week": 4,
            "time_window": "morning_peak",
        },
        "transportation_preference": "metro_transit",
        "outdoor_activity_habits": ["morning_walk", "children_outdoor_play"],
        "indoor_air_purifier": {
            "available": True,
            "purifier_count": 2,
            "has_kitchen_exhaust": True,
        },
        "sustainability_preferences": ["low_emission_commute", "indoor_air_hygiene"],
        "complete_onboarding": True,
    }
    put_family = client.put("/api/v1/profile/family", json=family_payload, headers=headers)
    assert put_family.status_code == 200
    saved_family = put_family.json()
    assert saved_family["family_size"] == 4
    assert saved_family["location"]["city"] == "Gurugram"
    assert saved_family["indoor_air_purifier"]["purifier_count"] == 2
    assert saved_family["daily_commute"]["distance_km"] == 22.5

    put_prefs = client.put(
        "/api/v1/profile/preferences",
        json={
            "temperature_unit": "fahrenheit",
            "aqi_standard": "US_EPA",
            "aqi_alert_threshold": 150,
            "notifications_enabled": False,
            "daily_summary_opt_in": True,
            "privacy_minimal_mode": True,
        },
        headers=headers,
    )
    assert put_prefs.status_code == 200
    assert put_prefs.json()["temperature_unit"] == "fahrenheit"
    assert put_prefs.json()["aqi_alert_threshold"] == 150

    patch_user = client.patch(
        "/api/v1/profile/me",
        json={"full_name": "Rishik Updated"},
        headers=headers,
    )
    assert patch_user.status_code == 200
    assert patch_user.json()["full_name"] == "Rishik Updated"

    bundle = client.get("/api/v1/auth/me", headers=headers)
    assert bundle.status_code == 200
    body = bundle.json()
    assert body["user"]["full_name"] == "Rishik Updated"
    assert body["user"]["onboarding_completed"] is True
    assert body["family_profile"]["transportation_preference"] == "metro_transit"
    assert body["preferences"]["aqi_alert_threshold"] == 150


def test_user_data_isolation_blocks_cross_user_access(client) -> None:
    user_a = _register_user(client, "usera@example.com", "User A").json()
    user_b = _register_user(client, "userb@example.com", "User B").json()

    headers_a = {"Authorization": f"Bearer {user_a['access_token']}"}
    headers_b = {"Authorization": f"Bearer {user_b['access_token']}"}

    # Update User A family size to 5
    client.put(
        "/api/v1/profile/family",
        json={
            "location": {"name": "Bengaluru · Indiranagar", "city": "Bengaluru", "zone": "Indiranagar", "country": "India"},
            "family_size": 5,
            "complete_onboarding": True,
        },
        headers=headers_a,
    )

    # User B reading their own profile sees family_size == 1 (never User A's 5)
    own_b = client.get("/api/v1/profile/family", headers=headers_b)
    assert own_b.status_code == 200
    assert own_b.json()["family_size"] == 1
    assert own_b.json()["user_id"] == user_b["user"]["id"]

    # User B explicitly requesting User A's scoped family/preferences receives 403 Forbidden
    idor_family = client.get(f"/api/v1/profile/family/{user_a['user']['id']}", headers=headers_b)
    assert idor_family.status_code == 403
    assert idor_family.json()["error"]["code"] == "FORBIDDEN_RESOURCE_ACCESS"

    idor_prefs = client.get(f"/api/v1/profile/preferences/{user_a['user']['id']}", headers=headers_b)
    assert idor_prefs.status_code == 403
    assert idor_prefs.json()["error"]["code"] == "FORBIDDEN_RESOURCE_ACCESS"

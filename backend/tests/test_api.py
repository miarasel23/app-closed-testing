"""End-to-end API integration tests for AppTestHub."""

import io
import zipfile


def _register_and_login(client, email: str, role: str = "developer"):
    reg = client.post(
        "/api/auth/register",
        json={
            "email": email,
            "password": "StrongPassword123!",
            "full_name": f"Test {role.title()}",
            "role": role,
            "country": "United States",
            "device_model": "Pixel 8",
            "android_version": "14",
        },
    )
    assert reg.status_code == 201, reg.text
    data = reg.json()
    return data["user"], data["tokens"]["access_token"], data["tokens"]["refresh_token"]


def test_health_check(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_cannot_self_register_as_super_admin(client):
    r = client.post(
        "/api/auth/register",
        json={
            "email": "hacker@example.com",
            "password": "StrongPassword123!",
            "full_name": "Bad Actor",
            "role": "super_admin",
        },
    )
    assert r.status_code == 422


def test_auth_refresh_and_me(client):
    user, access, refresh = _register_and_login(client, "dev1@apptesthub.io", "developer")
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {access}"})
    assert me.status_code == 200
    assert me.json()["email"] == "dev1@apptesthub.io"
    assert "developer" in me.json()["roles"]

    ref = client.post("/api/auth/refresh", json={"refresh_token": refresh})
    assert ref.status_code == 200
    assert "access_token" in ref.json()


def test_application_apk_validation_and_project_creation(client):
    _, dev_token, _ = _register_and_login(client, "dev2@apptesthub.io", "developer")
    headers = {"Authorization": f"Bearer {dev_token}"}

    # Invalid package name should fail
    bad_app = client.post(
        "/api/applications",
        headers=headers,
        json={"app_name": "BadApp", "package_name": "invalid_pkg"},
    )
    assert bad_app.status_code == 422

    # Valid application creation
    good_app = client.post(
        "/api/applications",
        headers=headers,
        json={
            "app_name": "FocusNotes",
            "package_name": "com.example.focusnotes",
            "play_store_url": "https://play.google.com/store/apps/details?id=com.example.focusnotes",
            "closed_testing_url": "https://play.google.com/apps/testing/com.example.focusnotes",
            "version_name": "1.0.0",
            "version_code": 1,
            "testing_track": "closed",
        },
    )
    assert good_app.status_code == 201, good_app.text
    app_data = good_app.json()
    assert app_data["play_store_url_valid"] is True
    assert len(app_data["projects"]) == 1

    # Upload an invalid (non-APK) zip file -> should record validation_error & package_verified=False
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("dummy.txt", "not an apk")
    buf.seek(0)
    up = client.post(
        f"/api/applications/{app_data['id']}/builds",
        headers=headers,
        files={"file": ("app-release.apk", buf, "application/vnd.android.package-archive")},
    )
    assert up.status_code == 201
    assert up.json()["package_verified"] is False
    assert "AndroidManifest.xml is missing" in up.json()["validation_error"]


def test_scenario_builder_and_campaign_verification_workflow(client):
    _, dev_token, _ = _register_and_login(client, "dev3@apptesthub.io", "developer")
    tester_user, tester_token, _ = _register_and_login(client, "tester1@apptesthub.io", "tester")
    dev_h = {"Authorization": f"Bearer {dev_token}"}
    tester_h = {"Authorization": f"Bearer {tester_token}"}

    app_resp = client.post(
        "/api/applications",
        headers=dev_h,
        json={
            "app_name": "HabitPulse",
            "package_name": "com.example.habitpulse",
            "testing_track": "closed",
        },
    ).json()
    app_id = app_resp["id"]
    proj_id = app_resp["projects"][0]["id"]

    # Create scenario
    sc = client.post(
        "/api/scenarios",
        headers=dev_h,
        json={
            "application_id": app_id,
            "name": "User Login Flow",
            "starting_screen": "LoginActivity",
            "expected_result": "Dashboard appears",
            "steps": [
                {"step_order": 1, "action": "input", "target_selector": "email", "input_value": "test@user.com"},
                {"step_order": 2, "action": "tap", "target_selector": "login_btn", "expected_outcome": "Welcome"},
            ],
        },
    )
    assert sc.status_code == 201
    assert len(sc.json()["steps"]) == 2

    # Create campaign
    camp = client.post(
        "/api/campaigns",
        headers=dev_h,
        json={
            "project_id": proj_id,
            "application_id": app_id,
            "title": "HabitPulse 14-Day Closed Test",
            "package_name": "com.example.habitpulse",
            "start_date": "2026-12-15T00:00:00Z",
            "end_date": "2026-12-30T00:00:00Z",
            "required_tester_count": 12,
        },
    )
    assert camp.status_code == 201
    camp_id = camp.json()["id"]

    # Invite tester
    inv = client.post(
        f"/api/campaigns/{camp_id}/invite",
        headers=dev_h,
        json={"tester_ids": [tester_user["id"]], "notes": "Please test login & offline mode."},
    )
    assert inv.status_code == 200

    # Tester accepts invitation — must NOT mark opted_in_verified=True
    resp = client.post(f"/api/campaigns/{camp_id}/respond?accept=true", headers=tester_h)
    assert resp.status_code == 200

    detail = client.get(f"/api/campaigns/{camp_id}", headers=dev_h).json()
    assert detail["campaign"]["progress"]["accepted_invitations"] == 1
    assert detail["campaign"]["progress"]["verified_opt_ins"] == 0

    # Marking opt-in verified without source must fail
    bad_ver = client.post(
        f"/api/campaigns/{camp_id}/verify-participation",
        headers=dev_h,
        json={"tester_id": tester_user["id"], "opted_in_verified": True},
    )
    assert bad_ver.status_code == 400

    # Marking opt-in verified WITH explicit source succeeds
    ok_ver = client.post(
        f"/api/campaigns/{camp_id}/verify-participation",
        headers=dev_h,
        json={
            "tester_id": tester_user["id"],
            "opted_in_verified": True,
            "opt_in_verification_source": "Google Play Console Tester Screenshot",
        },
    )
    assert ok_ver.status_code == 200

    # Tester submits feedback
    fb = client.post(
        f"/api/campaigns/{camp_id}/feedback",
        headers=tester_h,
        json={
            "rating": 5,
            "summary": "Smooth onboarding",
            "detailed_feedback": "Installed from closed track and tested all login flows on Pixel 8.",
            "device_model": "Pixel 8",
            "android_version": "14",
        },
    )
    assert fb.status_code == 201


def test_testing_job_reports_and_dashboard_and_subscriptions(client):
    _, dev_token, _ = _register_and_login(client, "dev4@apptesthub.io", "developer")
    dev_h = {"Authorization": f"Bearer {dev_token}"}

    app_resp = client.post(
        "/api/applications",
        headers=dev_h,
        json={"app_name": "WalletTrack", "package_name": "com.example.wallettrack"},
    ).json()

    # Start testing job (no real ADB device connected in CI -> job fails honestly with clear message)
    job = client.post(
        "/api/testing/start",
        headers=dev_h,
        json={
            "project_id": app_resp["projects"][0]["id"],
            "application_id": app_resp["id"],
        },
    )
    assert job.status_code == 201
    job_id = job.json()["id"]

    # Fetch JSON and PDF reports
    json_rep = client.get(f"/api/reports/{job_id}/json", headers=dev_h)
    assert json_rep.status_code == 200
    assert json_rep.headers["content-type"] == "application/json"

    pdf_rep = client.get(f"/api/reports/{job_id}/pdf", headers=dev_h)
    assert pdf_rep.status_code == 200
    assert pdf_rep.headers["content-type"] == "application/pdf"
    assert pdf_rep.content.startswith(b"%PDF")

    # Dashboard overview & analytics
    ov = client.get("/api/dashboard/overview", headers=dev_h)
    assert ov.status_code == 200
    assert ov.json()["total_projects"] >= 1

    an = client.get("/api/dashboard/analytics", headers=dev_h)
    assert an.status_code == 200

    # Subscriptions
    plans = client.get("/api/subscriptions/plans")
    assert plans.status_code == 200
    assert len(plans.json()) == 4

    sub = client.post("/api/subscriptions/change", headers=dev_h, json={"plan_code": "professional"})
    assert sub.status_code == 200
    assert sub.json()["plan_code"] == "professional"

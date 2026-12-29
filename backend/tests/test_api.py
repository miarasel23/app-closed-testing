"""End-to-end integration tests for OmniControl Multi-Device Remote Control System."""

import io
import uuid
from datetime import datetime, timedelta, timezone

from app.core.database import SessionLocal
from app.core.security import hash_password
from app.models.core import Role, SavedPackage, User, UserRole


def _create_user_and_login(client, email: str, role: str = "operator"):
    db = SessionLocal()
    try:
        r = db.query(Role).filter(Role.name == role).first()
        if not r:
            r = Role(name=role, description=role)
            db.add(r)
            db.flush()
        u = db.query(User).filter(User.email == email).first()
        if not u:
            u = User(email=email, password_hash=hash_password("StrongPassword123!"), full_name=f"Test {role}", is_active=True)
            db.add(u)
            db.flush()
            db.add(UserRole(user_id=u.id, role_id=r.id))
            db.commit()
    finally:
        db.close()

    login = client.post("/api/auth/login", json={"email": email, "password": "StrongPassword123!"})
    assert login.status_code == 200, login.text
    data = login.json()
    return data["user"], data["tokens"]["access_token"], data["tokens"]["refresh_token"]


def test_health_register_removed_and_auth(client):
    assert client.get("/api/health").json()["service"] == "OmniControl"

    # Register endpoint must be removed
    reg = client.post(
        "/api/auth/register",
        json={"email": "new@example.com", "password": "StrongPassword123!", "full_name": "New"},
    )
    assert reg.status_code in {404, 405}

    _, access, refresh = _create_user_and_login(client, f"op1_{uuid.uuid4().hex[:6]}@omnicontrol.io", "operator")
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {access}"})
    assert me.status_code == 200

    ref = client.post("/api/auth/refresh", json={"refresh_token": refresh})
    assert ref.status_code == 200


def test_dynamic_pricing_and_multi_package_submission(client):
    _, admin_token, _ = _create_user_and_login(client, f"adm_{uuid.uuid4().hex[:6]}@omnicontrol.io", "admin")
    admin_h = {"Authorization": f"Bearer {admin_token}"}

    # Admin sets dynamic price to $12.50 per package
    upd = client.put("/api/admin/pricing", headers=admin_h, json={"price_per_package": 12.5})
    assert upd.status_code == 200
    assert upd.json()["price_per_package"] == 12.5

    # Public submission with 1 package -> $12.50
    s1 = client.post(
        "/api/submissions",
        json={"phone_number": "+8801700000001", "package_names": ["com.example.one"]},
    )
    assert s1.status_code == 201
    assert s1.json()["package_count"] == 1
    assert s1.json()["total_price"] == 12.5

    # Public submission with 3 packages -> $37.50
    s3 = client.post(
        "/api/submissions",
        json={
            "phone_number": "+8801700000002",
            "package_names": ["com.example.a", "com.example.b", "com.example.c"],
        },
    )
    assert s3.status_code == 201
    assert s3.json()["package_count"] == 3
    assert s3.json()["total_price"] == 37.5

    # Admin lists submissions
    lst = client.get("/api/submissions", headers=admin_h)
    assert lst.status_code == 200
    assert len(lst.json()) >= 2


def test_pairing_multi_device_sync_control_and_revocation(client):
    _, token, _ = _create_user_and_login(client, f"op2_{uuid.uuid4().hex[:6]}@omnicontrol.io", "operator")
    h = {"Authorization": f"Bearer {token}"}

    grp = client.post("/api/groups", headers=h, json={"name": "QA Android Fleet", "color": "#635BFF"})
    assert grp.status_code == 201
    group_id = grp.json()["id"]

    p1 = client.post("/api/pairing/create", headers=h, json={"group_id": group_id}).json()
    p2 = client.post("/api/pairing/create", headers=h, json={"group_id": group_id}).json()

    d1 = client.post(
        "/api/pairing/authorize",
        json={
            "pairing_code": p1["code"],
            "device_uid": f"android-1-{uuid.uuid4().hex[:6]}",
            "device_name": "Moto G05 Lab",
            "device_type": "android",
            "model": "moto g05",
            "os_version": "Android 15",
            "network_type": "wifi",
            "screen_width": 720,
            "screen_height": 1600,
            "battery_level": 85,
            "accessibility_enabled": True,
            "screen_capture_granted": True,
        },
    ).json()

    d2 = client.post(
        "/api/pairing/authorize",
        json={
            "pairing_code": p2["code"],
            "device_uid": f"android-2-{uuid.uuid4().hex[:6]}",
            "device_name": "Pixel 8 Remote",
            "device_type": "android",
            "model": "Pixel 8",
            "os_version": "Android 14",
            "network_type": "cellular",
            "screen_width": 1080,
            "screen_height": 2400,
            "battery_level": 92,
            "accessibility_enabled": True,
            "screen_capture_granted": True,
        },
    ).json()

    with (
        client.websocket_connect(f"/ws/device/{d1['device_uid']}?token={d1['device_token']}") as ws1,
        client.websocket_connect(f"/ws/device/{d2['device_uid']}?token={d2['device_token']}") as ws2,
    ):
        ws1.send_json({"type": "telemetry", "battery_level": 84, "network_type": "wifi"})

        sess = client.post(
            "/api/sessions",
            headers=h,
            json={"control_mode": "selected", "target_device_ids": [d1["device_id"], d2["device_id"]]},
        ).json()

        dispatch = client.post(
            "/api/control/dispatch",
            headers=h,
            json={
                "control_mode": "selected",
                "target_device_ids": [d1["device_id"], d2["device_id"]],
                "session_id": sess["id"],
                "action_type": "tap",
                "payload": {"x_norm": 0.5, "y_norm": 0.75},
            },
        )
        assert dispatch.status_code == 200
        assert dispatch.json()["dispatched_count"] == 2

        msg1 = ws1.receive_json()
        msg2 = ws2.receive_json()
        assert msg1["action_type"] == "tap" and msg2["action_type"] == "tap"

        up = client.post(
            f"/api/control/files/{d1['device_id']}",
            headers=h,
            files={"file": ("notes.txt", io.BytesIO(b"hello"), "text/plain")},
        )
        assert up.status_code == 200
        assert ws1.receive_json()["type"] == "file_transfer_request"

    rev = client.post(f"/api/devices/{d2['device_id']}/revoke", headers=h)
    assert rev.status_code == 200

    rep = client.get("/api/reports?package_name=com.example.app")
    assert rep.status_code == 200


def test_saved_packages_expiry_and_batch_validation(client):
    _, token, _ = _create_user_and_login(client, f"saved_{uuid.uuid4().hex[:6]}@omnicontrol.io")
    h = {"Authorization": f"Bearer {token}"}

    # 1. Save via Play Store URL
    res1 = client.post(
        "/api/saved-packages",
        headers=h,
        json={"package_name": "https://play.google.com/store/apps/details?id=com.example.savedapp"},
    )
    assert res1.status_code == 201, res1.text
    pkg1 = res1.json()
    assert pkg1["package_name"] == "com.example.savedapp"
    assert pkg1["source_url"] == "https://play.google.com/store/apps/details?id=com.example.savedapp"
    assert pkg1["days_remaining"] >= 59

    # 2. Save a second package
    res2 = client.post("/api/saved-packages", headers=h, json={"package_name": "com.example.keepapp"})
    assert res2.status_code == 201
    pkg2 = res2.json()

    # 3. Verify GET returns both
    listed = client.get("/api/saved-packages", headers=h)
    assert listed.status_code == 200
    assert len(listed.json()) == 2

    # 4. Expire pkg1 in DB (past 60 days) and verify auto-purge on GET
    db = SessionLocal()
    try:
        row = db.query(SavedPackage).filter(SavedPackage.id == pkg1["id"]).first()
        row.expires_at = datetime.now(timezone.utc) - timedelta(days=1)
        db.commit()
    finally:
        db.close()

    listed_after = client.get("/api/saved-packages", headers=h)
    assert listed_after.status_code == 200
    names_after = [p["package_name"] for p in listed_after.json()]
    assert "com.example.savedapp" not in names_after
    assert "com.example.keepapp" in names_after

    # 5. Delete pkg2 explicitly
    del_res = client.delete(f"/api/saved-packages/{pkg2['id']}", headers=h)
    assert del_res.status_code == 200
    assert client.get("/api/saved-packages", headers=h).json() == []

    # 6. Batch validation enforces minimum 15 runs per package
    bad_batch = client.post(
        "/api/control/batch-check",
        headers=h,
        json={"package_names": ["com.example.keepapp"], "runs_per_package": 10},
    )
    assert bad_batch.status_code == 422

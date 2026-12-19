"""End-to-end integration tests for OmniControl Multi-Device Remote Control System."""

import io


def _register_and_login(client, email: str, role: str = "operator"):
    r = client.post(
        "/api/auth/register",
        json={
            "email": email,
            "password": "StrongPassword123!",
            "full_name": f"Test {role.title()}",
            "role": role,
        },
    )
    assert r.status_code == 201, r.text
    data = r.json()
    return data["user"], data["tokens"]["access_token"], data["tokens"]["refresh_token"]


def test_health_and_auth_rbac(client):
    assert client.get("/api/health").json()["service"] == "OmniControl"

    bad = client.post(
        "/api/auth/register",
        json={
            "email": "bad@example.com",
            "password": "StrongPassword123!",
            "full_name": "Bad",
            "role": "admin",
        },
    )
    assert bad.status_code == 422

    _, access, refresh = _register_and_login(client, "op1@omnicontrol.io", "operator")
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {access}"})
    assert me.status_code == 200
    assert me.json()["email"] == "op1@omnicontrol.io"

    ref = client.post("/api/auth/refresh", json={"refresh_token": refresh})
    assert ref.status_code == 200


def test_pairing_multi_device_sync_control_and_revocation(client):
    _, token, _ = _register_and_login(client, "op2@omnicontrol.io", "operator")
    h = {"Authorization": f"Bearer {token}"}

    # 1. Create a device group
    grp = client.post("/api/groups", headers=h, json={"name": "QA Android Fleet", "color": "#635BFF"})
    assert grp.status_code == 201
    group_id = grp.json()["id"]

    # 2. Generate two pairing codes and authorize two devices (Android + Windows PC)
    p1 = client.post("/api/pairing/create", headers=h, json={"group_id": group_id}).json()
    p2 = client.post("/api/pairing/create", headers=h, json={"group_id": group_id}).json()

    d1 = client.post(
        "/api/pairing/authorize",
        json={
            "pairing_code": p1["code"],
            "device_uid": "android-moto-g05",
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
            "device_uid": "android-pixel-8",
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

    # 3. Connect both devices concurrently over WebSocket
    with (
        client.websocket_connect(f"/ws/device/{d1['device_uid']}?token={d1['device_token']}") as ws1,
        client.websocket_connect(f"/ws/device/{d2['device_uid']}?token={d2['device_token']}") as ws2,
    ):
        # Send telemetry from device 1
        ws1.send_json({"type": "telemetry", "battery_level": 84, "network_type": "wifi"})

        # Check summary shows 2 online devices
        summary = client.get("/api/dashboard/summary", headers=h).json()
        assert summary["total_registered_devices"] == 2
        assert summary["online_devices"] == 2

        # Create synchronized session
        sess = client.post(
            "/api/sessions",
            headers=h,
            json={
                "control_mode": "selected",
                "target_device_ids": [d1["device_id"], d2["device_id"]],
                "master_device_id": d1["device_id"],
            },
        ).json()

        # Dispatch synchronized tap to BOTH devices simultaneously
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
        assert msg1["type"] == "command" and msg1["action_type"] == "tap"
        assert msg2["type"] == "command" and msg2["action_type"] == "tap"

        # File transfer permission request
        up = client.post(
            f"/api/control/files/{d1['device_id']}",
            headers=h,
            files={"file": ("notes.txt", io.BytesIO(b"hello device"), "text/plain")},
        )
        assert up.status_code == 200
        ft_msg = ws1.receive_json()
        assert ft_msg["type"] == "file_transfer_request"

        # End session
        end = client.post(f"/api/sessions/{sess['id']}/end", headers=h)
        assert end.json()["status"] == "ended"

    # 4. Revoke device 2 and confirm WebSocket reconnect is rejected
    rev = client.post(f"/api/devices/{d2['device_id']}/revoke", headers=h)
    assert rev.status_code == 200

    try:
        with client.websocket_connect(f"/ws/device/{d2['device_uid']}?token={d2['device_token']}"):
            assert False, "Revoked device should not be allowed to connect"
    except Exception:
        pass

    # 5. Activity logs & ICE servers
    logs = client.get("/api/logs", headers=h)
    assert logs.status_code == 200
    assert len(logs.json()) >= 4

    ice = client.get("/api/webrtc/ice-servers", headers=h)
    assert ice.status_code == 200
    assert len(ice.json()["iceServers"]) >= 1


def test_ai_agent_ui_inspector_and_guardrail(client):
    from app.realtime.ui_inspector import parse_ui_xml

    sample_xml = """<hierarchy rotation="0">
      <node index="0" text="Login" resource-id="com.app:id/btn_login" class="android.widget.Button" clickable="true" bounds="[100,200][300,300]" />
    </hierarchy>"""
    elements, xml_hash = parse_ui_xml(sample_xml, 400, 1000)
    assert len(elements) == 1
    assert elements[0]["text"] == "Login"
    assert elements[0]["x_norm"] == 0.5
    assert elements[0]["y_norm"] == 0.25
    assert len(xml_hash) > 0

    _, token, _ = _register_and_login(client, "op_ai@omnicontrol.io", "operator")
    h = {"Authorization": f"Bearer {token}"}

    st = client.get("/api/ai-agent/status", headers=h)
    assert st.status_code == 200
    assert "ollama_online" in st.json()

    blocked = client.post(
        "/api/ai-agent/run",
        headers=h,
        json={
            "device_id": 1,
            "package_name": "com.android.vending",
            "goal": "Check Play Store",
        },
    )
    assert blocked.status_code == 400
    assert "guardrail" in blocked.json()["detail"].lower()

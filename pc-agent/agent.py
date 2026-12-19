"""Cross-platform PC Agent (Windows / macOS / Linux) for OmniControl."""

import argparse
import asyncio
import json
import platform
import socket
import uuid

import httpx
import websockets


async def run_pc_agent(server_url: str, pairing_code: str, device_name: str):
    device_uid = f"pc-{uuid.getnode():x}"
    async with httpx.AsyncClient(timeout=15.0) as client:
        resp = await client.post(
            f"{server_url.rstrip('/')}/api/pairing/authorize",
            json={
                "pairing_code": pairing_code,
                "device_uid": device_uid,
                "device_name": device_name or socket.gethostname(),
                "device_type": "windows" if platform.system().lower() == "windows" else "macos",
                "model": platform.machine(),
                "os_version": f"{platform.system()} {platform.release()}",
                "network_type": "ethernet",
                "accessibility_enabled": True,
                "screen_capture_granted": False,
            },
        )
        resp.raise_for_status()
        auth = resp.json()

    ws_url = auth["ws_url"]
    print(f"Authorized as {device_uid}. Connecting to {ws_url}")

    while True:
        try:
            async with websockets.connect(ws_url, ping_interval=20) as ws:
                print("Connected to OmniControl central server.")
                while True:
                    raw = await ws.recv()
                    msg = json.loads(raw)
                    print("Received:", msg)
                    if msg.get("type") == "disconnect":
                        return
                    if msg.get("type") == "command":
                        await ws.send(
                            json.dumps(
                                {
                                    "type": "command_ack",
                                    "command_id": msg.get("command_id"),
                                    "success": True,
                                    "detail": f"PC received {msg.get('action_type')}",
                                }
                            )
                        )
        except Exception as exc:
            print(f"Connection lost ({exc}). Reconnecting in 5s...")
            await asyncio.sleep(5)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="OmniControl PC Agent")
    parser.add_argument("--server", required=True, help="e.g. http://localhost:8000")
    parser.add_argument("--code", required=True, help="6-digit pairing code")
    parser.add_argument("--name", default="", help="Display name for this PC")
    args = parser.parse_args()
    asyncio.run(run_pc_agent(args.server, args.code, args.name))

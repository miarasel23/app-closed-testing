"""AI Mobile Control & QA Agent powered by a small local LLM (Ollama)."""

import json
import re
import shutil
import subprocess
import time
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException
import httpx
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.deps import get_current_user, log_activity, require_roles
from app.core.socketio_server import sio
from app.models.core import ManagedDevice, TestReport, User
from app.realtime.hub import hash_device_token
from app.realtime.ui_inspector import capture_ui_tree, get_foreground_package

router = APIRouter(prefix="/ai-agent", tags=["AI Mobile Agent"])

BLOCKED_PACKAGES = {"com.android.vending", "com.google.android.packageinstaller"}

SYSTEM_PROMPT = """You are an autonomous Android QA Agent controlling a mobile app to verify its functions.
Given the user's testing GOAL, recent step history, and the current screen's interactive UI elements (with normalized coordinates x_norm, y_norm in [0, 1]), choose the NEXT single action.

Respond ONLY with valid JSON matching this schema:
{
  "thought": "brief reasoning",
  "action": "tap" | "input" | "swipe" | "back" | "assert" | "done",
  "x_norm": 0.5,
  "y_norm": 0.5,
  "text": "optional text for input",
  "direction": "up" | "down" | "left" | "right",
  "expected_change": "what should happen",
  "status": "in_progress" | "passed" | "failed"
}
Use action="done" with status="passed" when the goal is verified, or status="failed" if a bug/broken flow is found."""


class AiAgentRunRequest(BaseModel):
    device_id: int
    package_name: str = Field(min_length=3, max_length=200)
    goal: str = Field(min_length=4, max_length=500)
    model: str = Field(default=settings.OLLAMA_MODEL, max_length=100)
    max_steps: int = Field(default=12, ge=1, le=25)


@router.get("/status")
async def get_ai_agent_status(current_user: User = Depends(get_current_user)):
    """Check if local Ollama runtime is reachable and list available small models."""
    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            resp = await client.get(f"{settings.OLLAMA_URL.rstrip('/')}/api/tags")
            if resp.status_code == 200:
                models = [m["name"] for m in resp.json().get("models", [])]
                return {
                    "ollama_online": True,
                    "ollama_url": settings.OLLAMA_URL,
                    "default_model": settings.OLLAMA_MODEL,
                    "models": models,
                }
    except Exception:
        pass
    return {
        "ollama_online": False,
        "ollama_url": settings.OLLAMA_URL,
        "default_model": settings.OLLAMA_MODEL,
        "models": [],
        "setup_hint": "Install Ollama and run: ollama serve && ollama pull qwen2.5:3b",
    }


def _extract_package(raw: str) -> str:
    raw = raw.strip()
    m_id = re.search(r"[?&]id=([a-zA-Z0-9_.]+)", raw)
    if m_id:
        return m_id.group(1)
    m_test = re.search(r"/apps/testing/([a-zA-Z0-9_.]+)", raw)
    if m_test:
        return m_test.group(1)
    return raw


@router.post("/run")
async def run_ai_mobile_agent(
    payload: AiAgentRunRequest,
    current_user: User = Depends(require_roles("operator", "admin")),
    db: Session = Depends(get_db),
):
    """Run an autonomous small-LLM mobile QA loop against an installed target app."""
    pkg = _extract_package(payload.package_name)
    if pkg in BLOCKED_PACKAGES:
        raise HTTPException(
            status_code=400,
            detail="Policy guardrail: AI agent cannot target Google Play Store or system installer.",
        )

    dev = (
        db.query(ManagedDevice)
        .filter(ManagedDevice.id == payload.device_id, ManagedDevice.deleted_at.is_(None))
        .first()
    )
    if not dev or not dev.is_authorized or dev.connection_status != "online":
        raise HTTPException(status_code=404, detail="Target device not found or offline.")
    if dev.device_token_hash != hash_device_token("adb-local"):
        raise HTTPException(status_code=400, detail="AI UI tree inspector currently requires an online ADB device.")

    adb_bin = shutil.which("adb") or "/Users/mdraselmia/Library/Android/sdk/platform-tools/adb"
    inst = subprocess.run([adb_bin, "-s", dev.device_uid, "shell", "pm", "path", pkg], capture_output=True, text=True, timeout=6)
    if "package:" not in inst.stdout:
        raise HTTPException(status_code=400, detail=f"Package '{pkg}' is not installed on {dev.device_name}.")

    # Verify Ollama is online before starting
    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            ping = await client.get(f"{settings.OLLAMA_URL.rstrip('/')}/api/tags")
            if ping.status_code != 200:
                raise RuntimeError("Ollama returned non-200")
    except Exception:
        raise HTTPException(
            status_code=503,
            detail="Local Ollama AI runtime is not running. Start it with: ollama serve && ollama pull qwen2.5:3b",
        )

    w = dev.screen_width or 720
    h = dev.screen_height or 1600
    subprocess.run([adb_bin, "-s", dev.device_uid, "logcat", "-c"], capture_output=True, timeout=5)
    subprocess.run(
        [adb_bin, "-s", dev.device_uid, "shell", "monkey", "-p", pkg, "-c", "android.intent.category.LAUNCHER", "1"],
        capture_output=True, text=True, timeout=10
    )
    time.sleep(1.5)

    steps_log: List[Dict[str, Any]] = []
    recent_hashes: List[str] = []
    final_status = "completed"
    crashes = 0
    anrs = 0

    for step_num in range(1, payload.max_steps + 1):
        fg = get_foreground_package(dev.device_uid)
        if fg and fg in BLOCKED_PACKAGES:
            subprocess.run([adb_bin, "-s", dev.device_uid, "shell", "input", "keyevent", "4"], capture_output=True, timeout=5)
            final_status = "halted_guardrail"
            break

        elements, xml_hash = capture_ui_tree(dev.device_uid, w, h)
        recent_hashes.append(xml_hash)
        if len(recent_hashes) >= 3 and len(set(recent_hashes[-3:])) == 1 and xml_hash:
            subprocess.run([adb_bin, "-s", dev.device_uid, "shell", "input", "keyevent", "4"], capture_output=True, timeout=5)
            steps_log.append({"step": step_num, "thought": "Stagnation detected (3 identical screens), pressing back.", "action": "back"})
            await sio.emit("ai_agent_step", {"device_id": dev.id, "step": step_num, "action": "back", "thought": "Stagnation detected, pressing back."})
            time.sleep(1.0)
            continue

        user_prompt = json.dumps(
            {
                "goal": payload.goal,
                "package": pkg,
                "step": step_num,
                "history": [{"step": s["step"], "action": s["action"], "thought": s["thought"]} for s in steps_log[-4:]],
                "ui_elements": elements[:30],
            }
        )

        async with httpx.AsyncClient(timeout=30.0) as client:
            ai_resp = await client.post(
                f"{settings.OLLAMA_URL.rstrip('/')}/api/chat",
                json={
                    "model": payload.model,
                    "format": "json",
                    "stream": False,
                    "messages": [
                        {"role": "system", "content": SYSTEM_PROMPT},
                        {"role": "user", "content": user_prompt},
                    ],
                },
            )
            ai_resp.raise_for_status()
            raw_content = ai_resp.json().get("message", {}).get("content", "{}")
            decision = json.loads(raw_content)

        action = decision.get("action", "done")
        thought = decision.get("thought", "")
        step_entry = {"step": step_num, "action": action, "thought": thought, "decision": decision}
        steps_log.append(step_entry)
        await sio.emit("ai_agent_step", {"device_id": dev.id, "step": step_num, "action": action, "thought": thought})

        if action == "done":
            final_status = decision.get("status", "passed")
            break
        elif action == "tap":
            x = int(float(decision.get("x_norm", 0.5)) * w)
            y = int(float(decision.get("y_norm", 0.5)) * h)
            subprocess.run([adb_bin, "-s", dev.device_uid, "shell", "input", "tap", str(x), str(y)], capture_output=True, timeout=6)
        elif action == "input":
            x = int(float(decision.get("x_norm", 0.5)) * w)
            y = int(float(decision.get("y_norm", 0.5)) * h)
            txt = str(decision.get("text", "")).replace(" ", "%s")
            subprocess.run([adb_bin, "-s", dev.device_uid, "shell", "input", "tap", str(x), str(y)], capture_output=True, timeout=6)
            time.sleep(0.3)
            subprocess.run([adb_bin, "-s", dev.device_uid, "shell", "input", "text", txt], capture_output=True, timeout=6)
        elif action == "swipe":
            cx, cy = w // 2, h // 2
            coords = {
                "up": (cx, int(h * 0.75), cx, int(h * 0.25)),
                "down": (cx, int(h * 0.25), cx, int(h * 0.75)),
                "left": (int(w * 0.8), cy, int(w * 0.2), cy),
                "right": (int(w * 0.2), cy, int(w * 0.8), cy),
            }.get(decision.get("direction", "up"), (cx, int(h * 0.75), cx, int(h * 0.25)))
            subprocess.run([adb_bin, "-s", dev.device_uid, "shell", "input", "swipe", *map(str, coords), "300"], capture_output=True, timeout=6)
        elif action == "back":
            subprocess.run([adb_bin, "-s", dev.device_uid, "shell", "input", "keyevent", "4"], capture_output=True, timeout=6)

        time.sleep(1.2)
        pid_chk = subprocess.run([adb_bin, "-s", dev.device_uid, "shell", "pidof", pkg], capture_output=True, text=True, timeout=5)
        if not pid_chk.stdout.strip():
            final_status = "crashed"
            break

    lc = subprocess.run([adb_bin, "-s", dev.device_uid, "logcat", "-d", "-t", "300"], capture_output=True, text=True, timeout=8)
    pkg_lines = "\n".join(line for line in lc.stdout.splitlines() if pkg in line)
    crashes = len(re.findall(r"(FATAL EXCEPTION|AndroidRuntime:.*Exception|Process .* has died)", pkg_lines, re.IGNORECASE))
    anrs = len(re.findall(r"(ANR in |Application Not Responding)", pkg_lines, re.IGNORECASE))
    if crashes > 0 or anrs > 0:
        final_status = "failed_stability"

    db.add(
        TestReport(
            operator_id=current_user.id,
            device_id=dev.id,
            device_name=dev.device_name,
            model=dev.model,
            package_name=pkg,
            test_type="ai_agent",
            installed=True,
            launch_ok=True,
            ui_ok=final_status in {"passed", "completed"},
            stability_ok=crashes == 0 and anrs == 0,
            crash_count=crashes,
            anr_count=anrs,
            status="passed" if final_status in {"passed", "completed"} and crashes == 0 and anrs == 0 else "failed",
            detail=f"AI Agent ({payload.model}) executed {len(steps_log)} step(s): {final_status}",
        )
    )
    db.commit()

    log_activity(
        db,
        user_id=current_user.id,
        device_id=dev.id,
        event_type="ai_agent.run",
        message=f"AI Agent ({payload.model}) ran {len(steps_log)} step(s) on {pkg} -> {final_status}",
    )

    return {
        "package_name": pkg,
        "device_name": dev.device_name,
        "model": payload.model,
        "status": final_status,
        "steps_executed": len(steps_log),
        "crash_count": crashes,
        "anr_count": anrs,
        "steps": steps_log,
    }

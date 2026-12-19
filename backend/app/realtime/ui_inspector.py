"""Android UI hierarchy inspector via ADB uiautomator dump."""

import hashlib
import re
import shutil
import subprocess
from typing import Any, Dict, List, Optional
import xml.etree.ElementTree as ET

BOUNDS_RE = re.compile(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]")


def _adb_bin() -> str:
    return shutil.which("adb") or "/Users/mdraselmia/Library/Android/sdk/platform-tools/adb"


def get_foreground_package(serial: str) -> Optional[str]:
    """Return the currently focused Android package name."""
    res = subprocess.run(
        [_adb_bin(), "-s", serial, "shell", "dumpsys", "window", "displays"],
        capture_output=True,
        text=True,
        timeout=6,
        check=False,
    )
    for line in res.stdout.splitlines():
        if "mCurrentFocus" in line or "mFocusedApp" in line:
            m = re.search(r"([a-zA-Z0-9_]+(?:\.[a-zA-Z0-9_]+)+)/", line)
            if m:
                return m.group(1)
    return None


def parse_ui_xml(xml_text: str, screen_w: int, screen_h: int) -> tuple[List[Dict[str, Any]], str]:
    """Parse uiautomator XML into compact interactive elements with normalized center coordinates."""
    elements: List[Dict[str, Any]] = []
    if "<hierarchy" not in xml_text:
        return elements, ""

    xml_start = xml_text.index("<hierarchy")
    xml_clean = xml_text[xml_start:]
    xml_hash = hashlib.sha1(xml_clean.encode("utf-8", errors="ignore")).hexdigest()[:12]

    try:
        root = ET.fromstring(xml_clean)
    except ET.ParseError:
        return elements, xml_hash

    w_ref = max(1, screen_w)
    h_ref = max(1, screen_h)

    for node in root.iter("node"):
        clickable = node.attrib.get("clickable") == "true"
        scrollable = node.attrib.get("scrollable") == "true"
        text = (node.attrib.get("text") or "").strip()
        desc = (node.attrib.get("content-desc") or "").strip()
        res_id = (node.attrib.get("resource-id") or "").split("/")[-1]
        cls = (node.attrib.get("class") or "").split(".")[-1]
        bounds_str = node.attrib.get("bounds") or ""

        if not (clickable or scrollable or text or desc):
            continue

        m = BOUNDS_RE.match(bounds_str)
        if not m:
            continue
        x1, y1, x2, y2 = map(int, m.groups())
        cx = round(((x1 + x2) / 2.0) / w_ref, 4)
        cy = round(((y1 + y2) / 2.0) / h_ref, 4)

        elements.append(
            {
                "index": len(elements),
                "class": cls,
                "id": res_id or None,
                "text": text[:60] if text else None,
                "desc": desc[:60] if desc else None,
                "clickable": clickable,
                "scrollable": scrollable,
                "x_norm": cx,
                "y_norm": cy,
            }
        )
        if len(elements) >= 45:
            break

    return elements, xml_hash


def capture_ui_tree(serial: str, screen_w: int = 720, screen_h: int = 1600) -> tuple[List[Dict[str, Any]], str]:
    """Dump the current Android UI hierarchy via ADB and parse interactive nodes."""
    adb = _adb_bin()
    res = subprocess.run(
        [adb, "-s", serial, "shell", "uiautomator", "dump", "/sdcard/omnicontrol_ui.xml"],
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )
    if res.returncode != 0:
        return [], ""
    cat = subprocess.run(
        [adb, "-s", serial, "shell", "cat", "/sdcard/omnicontrol_ui.xml"],
        capture_output=True,
        text=True,
        timeout=8,
        check=False,
    )
    return parse_ui_xml(cat.stdout, screen_w, screen_h)

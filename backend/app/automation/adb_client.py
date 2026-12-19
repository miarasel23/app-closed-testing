"""Real ADB CLI wrapper for Android device inspection, installation, logcat, and metrics."""

from dataclasses import dataclass
import re
import subprocess
from typing import Dict, List, Optional

from app.core.config import settings


@dataclass
class AdbDeviceInfo:
    serial: str
    state: str
    model: str
    android_version: str
    api_level: Optional[int]
    screen_resolution: Optional[str]
    screen_density: Optional[int]
    cpu_abi: Optional[str]


class AdbClient:
    """Executes real ADB commands against connected Android devices or emulators."""

    def __init__(self, adb_path: str = settings.ADB_PATH) -> None:
        self.adb_path = adb_path

    def _run(self, args: List[str], timeout: int = 30) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [self.adb_path, *args],
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )

    def _shell(self, serial: str, cmd: str, timeout: int = 20) -> subprocess.CompletedProcess[str]:
        return self._run(["-s", serial, "shell", cmd], timeout=timeout)

    def _auto_connect_mdns(self) -> None:
        """Auto-connect to any discovered _adb-tls-connect._tcp mDNS wireless device."""
        try:
            mdns = self._run(["mdns", "services"], timeout=10)
            for line in mdns.stdout.splitlines():
                if "_adb-tls-connect._tcp" in line:
                    parts = line.split()
                    if parts:
                        ip_port = parts[-1]
                        if ":" in ip_port:
                            self._run(["connect", ip_port], timeout=10)
        except Exception:
            pass

    def list_connected_devices(self) -> List[AdbDeviceInfo]:
        """Query `adb devices -l` and inspect properties of online devices."""
        try:
            proc = self._run(["devices", "-l"], timeout=10)
            if "offline" in proc.stdout:
                self._run(["reconnect", "offline"], timeout=10)
                self._auto_connect_mdns()
                proc = self._run(["devices", "-l"], timeout=10)
            elif len(proc.stdout.splitlines()) <= 2:
                self._auto_connect_mdns()
                proc = self._run(["devices", "-l"], timeout=10)
        except Exception:
            return []
        if proc.returncode != 0:
            return []

        devices: List[AdbDeviceInfo] = []
        for line in proc.stdout.splitlines()[1:]:
            line = line.strip()
            if not line:
                continue
            parts = line.split()
            if len(parts) < 2:
                continue
            serial, state = parts[0], parts[1]
            if state != "device":
                continue

            model = self._get_prop(serial, "ro.product.model") or "Android Device"
            android_ver = self._get_prop(serial, "ro.build.version.release") or "unknown"
            sdk_raw = self._get_prop(serial, "ro.build.version.sdk")
            api_level = int(sdk_raw) if sdk_raw and sdk_raw.isdigit() else None
            cpu_abi = self._get_prop(serial, "ro.product.cpu.abi")
            resolution = self._get_screen_resolution(serial)
            density = self._get_screen_density(serial)

            devices.append(
                AdbDeviceInfo(
                    serial=serial,
                    state=state,
                    model=model,
                    android_version=android_ver,
                    api_level=api_level,
                    screen_resolution=resolution,
                    screen_density=density,
                    cpu_abi=cpu_abi,
                )
            )
        return devices

    def _get_prop(self, serial: str, prop: str) -> Optional[str]:
        res = self._shell(serial, f"getprop {prop}", timeout=10)
        val = res.stdout.strip()
        return val if res.returncode == 0 and val else None

    def _get_screen_resolution(self, serial: str) -> Optional[str]:
        res = self._shell(serial, "wm size", timeout=10)
        m = re.search(r"(\d+x\d+)", res.stdout)
        return m.group(1) if m else None

    def _get_screen_density(self, serial: str) -> Optional[int]:
        res = self._shell(serial, "wm density", timeout=10)
        m = re.search(r"(\d+)", res.stdout)
        return int(m.group(1)) if m else None

    def install_apk(self, serial: str, apk_path: str) -> tuple[bool, str]:
        res = self._run(["-s", serial, "install", "-r", "-d", apk_path], timeout=120)
        output = (res.stdout + "\n" + res.stderr).strip()
        success = res.returncode == 0 and "Success" in output
        return success, output

    def uninstall_package(self, serial: str, package_name: str) -> None:
        self._run(["-s", serial, "uninstall", package_name], timeout=30)

    def is_package_installed(self, serial: str, package_name: str) -> bool:
        res = self._shell(serial, f"pm path {package_name}", timeout=10)
        return res.returncode == 0 and "package:" in res.stdout

    def open_url(self, serial: str, url: str) -> tuple[bool, str]:
        res = self._shell(serial, f'am start -a android.intent.action.VIEW -d "{url}"', timeout=15)
        output = (res.stdout + "\n" + res.stderr).strip()
        return res.returncode == 0, output

    def pair_wireless(self, ip_port: str, pairing_code: str) -> tuple[bool, str]:
        res = self._run(["pair", ip_port.strip(), pairing_code.strip()], timeout=20)
        output = (res.stdout + "\n" + res.stderr).strip()
        return res.returncode == 0 and "Successfully paired" in output, output

    def connect_wireless(self, ip_port: str) -> tuple[bool, str]:
        res = self._run(["connect", ip_port.strip()], timeout=20)
        output = (res.stdout + "\n" + res.stderr).strip()
        ok = res.returncode == 0 and ("connected to" in output.lower() or "already connected" in output.lower())
        return ok, output

    def launch_app(self, serial: str, package_name: str) -> tuple[bool, int, str]:
        """Launch app via monkey or am start and measure startup time in ms."""
        import time

        start = time.monotonic()
        res = self._shell(
            serial,
            f"monkey -p {package_name} -c android.intent.category.LAUNCHER 1",
            timeout=20,
        )
        elapsed_ms = int((time.monotonic() - start) * 1000)
        output = (res.stdout + "\n" + res.stderr).strip()
        return res.returncode == 0 and "Events injected: 1" in output, elapsed_ms, output

    def is_app_running(self, serial: str, package_name: str) -> bool:
        res = self._shell(serial, f"pidof {package_name}", timeout=10)
        return res.returncode == 0 and bool(res.stdout.strip())

    def capture_screenshot(self, serial: str) -> Optional[bytes]:
        proc = subprocess.run(
            [self.adb_path, "-s", serial, "exec-out", "screencap", "-p"],
            capture_output=True,
            timeout=15,
            check=False,
        )
        if proc.returncode == 0 and proc.stdout:
            return proc.stdout
        return None

    def clear_logcat(self, serial: str) -> None:
        self._run(["-s", serial, "logcat", "-c"], timeout=10)

    def get_logcat(self, serial: str, lines: int = 300) -> str:
        res = self._run(["-s", serial, "logcat", "-d", "-t", str(lines)], timeout=15)
        return res.stdout

    def get_memory_mb(self, serial: str, package_name: str) -> Optional[float]:
        res = self._shell(serial, f"dumpsys meminfo {package_name}", timeout=15)
        m = re.search(r"TOTAL PSS:\s+(\d+)", res.stdout)
        if not m:
            m = re.search(r"TOTAL:\s+(\d+)", res.stdout)
        if m:
            return round(int(m.group(1)) / 1024.0, 2)
        return None

    def get_cpu_percent(self, serial: str, package_name: str) -> Optional[float]:
        res = self._shell(serial, f"dumpsys cpuinfo | grep {package_name}", timeout=15)
        m = re.search(r"([\d.]+)%", res.stdout)
        return float(m.group(1)) if m else None

    def set_wifi(self, serial: str, enabled: bool) -> bool:
        state = "enable" if enabled else "disable"
        res = self._shell(serial, f"svc wifi {state}", timeout=10)
        return res.returncode == 0

    def press_back(self, serial: str) -> None:
        self._shell(serial, "input keyevent 4", timeout=10)

    def scroll_down(self, serial: str) -> None:
        self._shell(serial, "input swipe 500 1500 500 500 300", timeout=10)

    def exercise_ui_events(self, serial: str, package_name: str, event_count: int = 40) -> tuple[bool, str]:
        """Inject controlled touch/motion/nav events strictly within the target package."""
        res = self._shell(
            serial,
            f"monkey -p {package_name} --throttle 200 --pct-touch 60 --pct-motion 25 --pct-nav 15 {event_count}",
            timeout=30,
        )
        output = (res.stdout + "\n" + res.stderr).strip()
        return res.returncode == 0, output

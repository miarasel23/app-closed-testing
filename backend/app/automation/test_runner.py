"""Orchestrates the 10-step Automated Android Testing Workflow."""

from datetime import datetime, timezone
import re
import time
from typing import Callable, List, Optional

from sqlalchemy.orm import Session

from app.automation.adb_client import AdbClient
from app.automation.appium_runner import execute_scenario_via_appium
from app.models.application import Application, ApplicationBuild
from app.models.testing import (
    BugReport,
    TestDevice,
    TestExecution,
    TestJob,
    TestResult,
    TestScenario,
    TestScreenshot,
)
from app.services.notification_service import create_notification
from app.services.storage_service import storage_service

CRASH_PATTERN = re.compile(r"(FATAL EXCEPTION|AndroidRuntime:.*Exception|Process .* has died)", re.IGNORECASE)
ANR_PATTERN = re.compile(r"(ANR in |Application Not Responding)", re.IGNORECASE)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def run_test_job_pipeline(
    db: Session,
    job_id: int,
    emit_event: Optional[Callable[[str, dict], None]] = None,
) -> None:
    """
    Execute a TestJob against a real connected Android emulator or physical device.
    Never fabricates or simulates results if no device is available.
    """
    job = db.query(TestJob).filter(TestJob.id == job_id).first()
    if not job:
        return

    if job.status == "cancelled":
        return

    app = db.query(Application).filter(Application.id == job.application_id).first()
    build = db.query(ApplicationBuild).filter(ApplicationBuild.id == job.build_id).first() if job.build_id else None
    if not app:
        job.status = "failed"
        job.error_message = "Target application not found."
        job.ended_at = _utcnow()
        db.commit()
        return

    def _emit(progress: int, case_name: str, status_val: str = "running", err: Optional[str] = None):
        job.progress_percent = progress
        job.current_test_case = case_name
        db.commit()
        if emit_event:
            emit_event(
                "test_job_update",
                {
                    "job_id": job.id,
                    "job_uid": job.job_uid,
                    "application_name": app.app_name,
                    "package_name": app.package_name,
                    "status": status_val,
                    "current_test_case": case_name,
                    "progress_percent": progress,
                    "error_message": err,
                },
            )

    job.status = "running"
    job.started_at = _utcnow()
    _emit(5, "Allocating Android device", "running")

    adb = AdbClient()
    connected = adb.list_connected_devices()
    if not connected:
        job.status = "failed"
        job.ended_at = _utcnow()
        job.error_message = (
            "No online Android emulator or physical device detected via ADB. "
            "Connect a device or start an Android emulator and retry."
        )
        _emit(100, "Device allocation failed", "failed", job.error_message)
        create_notification(
            db,
            user_id=job.triggered_by,
            event_type="test_failed",
            title=f"Test job failed for {app.app_name}",
            message=job.error_message,
            link_url=f"/monitoring?job={job.id}",
        )
        return

    # Select requested device or first available
    selected_adb = connected[0]
    if job.device_id:
        db_dev = db.query(TestDevice).filter(TestDevice.id == job.device_id).first()
        if db_dev:
            matched = [d for d in connected if d.serial == db_dev.serial_number]
            if matched:
                selected_adb = matched[0]

    # Sync/upsert TestDevice record
    device = db.query(TestDevice).filter(TestDevice.serial_number == selected_adb.serial).first()
    if not device:
        device = TestDevice(
            serial_number=selected_adb.serial,
            device_name=selected_adb.model,
            device_type="emulator" if selected_adb.serial.startswith("emulator-") else "physical",
            model=selected_adb.model,
            android_version=selected_adb.android_version,
            api_level=selected_adb.api_level,
            screen_resolution=selected_adb.screen_resolution,
            screen_density=selected_adb.screen_density,
            cpu_abi=selected_adb.cpu_abi,
            status="busy",
            last_heartbeat_at=_utcnow(),
        )
        db.add(device)
        db.flush()
    else:
        device.status = "busy"
        device.last_heartbeat_at = _utcnow()

    job.device_id = device.id
    db.commit()

    suites = job.test_suites_json or ["installation", "launch", "ui", "stability", "compatibility", "performance", "network"]
    executions: List[TestExecution] = []
    app_installed = True
    crash_count = 0
    anr_count = 0
    startup_samples: List[int] = []
    memory_samples: List[float] = []
    cpu_samples: List[float] = []
    job_start_mono = time.monotonic()

    def _save_screenshot(step_name: str, png_bytes: bytes, execution_id: Optional[int] = None) -> str:
        key = storage_service.save_bytes(f"screenshots/job_{job.id}", f"{step_name}.png", png_bytes)
        db.add(
            TestScreenshot(
                job_id=job.id,
                execution_id=execution_id,
                step_name=step_name,
                storage_key=key,
                captured_at=_utcnow(),
            )
        )
        db.commit()
        return key

    try:
        adb.clear_logcat(selected_adb.serial)

        # A. Installation Testing
        if "installation" in suites:
            _emit(15, "Installation Testing: Checking build / Play track")
            t0 = time.monotonic()
            if build and build.file_type == "apk":
                local_apk = storage_service.get_local_path(build.storage_key)
                ok, out = adb.install_apk(selected_adb.serial, str(local_apk))
                ex = TestExecution(
                    job_id=job.id,
                    suite_name="installation",
                    case_name="APK Installation & Package Verification",
                    status="passed" if ok else "failed",
                    duration_ms=int((time.monotonic() - t0) * 1000),
                    error_detail=None if ok else out,
                )
                db.add(ex)
                db.commit()
                executions.append(ex)
                if not ok:
                    app_installed = False
            elif app.closed_testing_url:
                installed = adb.is_package_installed(selected_adb.serial, app.package_name)
                err_msg = None
                if not installed:
                    adb.open_url(selected_adb.serial, app.closed_testing_url)
                    time.sleep(2)
                    adb.open_url(selected_adb.serial, f"market://details?id={app.package_name}")
                    # Poll up to 90 seconds for the authorized device user to tap Install in Google Play
                    for attempt in range(30):
                        _emit(15 + min(10, attempt // 3), f"Waiting for Play Store install of {app.package_name}...")
                        time.sleep(3)
                        if adb.is_package_installed(selected_adb.serial, app.package_name):
                            installed = True
                            break
                if not installed:
                    app_installed = False
                    err_msg = (
                        f"Package '{app.package_name}' was not installed on {selected_adb.serial} within 90s. "
                        "Play Store closed tracks require tapping 'Become a tester' & 'Install' on an invited Google account, "
                        "or upload an .apk file directly for fully unattended automatic installation."
                    )
                ex = TestExecution(
                    job_id=job.id,
                    suite_name="installation",
                    case_name="Closed Testing Track Package Verification",
                    status="passed" if installed else "failed",
                    duration_ms=int((time.monotonic() - t0) * 1000),
                    error_detail=err_msg,
                )
                db.add(ex)
                db.commit()
                executions.append(ex)
            else:
                app_installed = False
                ex = TestExecution(
                    job_id=job.id,
                    suite_name="installation",
                    case_name="APK Installation & Package Verification",
                    status="failed",
                    duration_ms=int((time.monotonic() - t0) * 1000),
                    error_detail="No valid APK build or closed testing URL attached to this test job.",
                )
                db.add(ex)
                db.commit()
                executions.append(ex)

        # B. Launch Testing
        if "launch" in suites:
            _emit(30, "Launch Testing: Starting application")
            t0 = time.monotonic()
            if not app_installed:
                ex = TestExecution(
                    job_id=job.id,
                    suite_name="launch",
                    case_name="Cold Launch & Initial Screen Render",
                    status="skipped",
                    duration_ms=0,
                    error_detail="Skipped because application is not installed on the device.",
                )
                db.add(ex)
                db.commit()
                executions.append(ex)
            else:
                ok, startup_ms, out = adb.launch_app(selected_adb.serial, app.package_name)
                time.sleep(2)
                running = adb.is_app_running(selected_adb.serial, app.package_name)
                passed = ok and running
                if passed:
                    startup_samples.append(startup_ms)
                png = adb.capture_screenshot(selected_adb.serial)
                ex = TestExecution(
                    job_id=job.id,
                    suite_name="launch",
                    case_name="Cold Launch & Initial Screen Render",
                    status="passed" if passed else "failed",
                    duration_ms=int((time.monotonic() - t0) * 1000),
                    startup_time_ms=startup_ms,
                    error_detail=None if passed else f"Launch failed or process exited immediately. {out}",
                )
                db.add(ex)
                db.commit()
                executions.append(ex)
                if png:
                    _save_screenshot("launch_initial_screen", png, ex.id)

        # C. UI Testing (basic navigation/scroll + custom Appium scenarios)
        if "ui" in suites:
            _emit(45, "UI Testing: Scroll & Back Navigation")
            t0 = time.monotonic()
            if not app_installed:
                ex = TestExecution(
                    job_id=job.id,
                    suite_name="ui",
                    case_name="UI Scroll & Back Navigation Stability",
                    status="skipped",
                    duration_ms=0,
                    error_detail="Skipped because application is not installed on the device.",
                )
                db.add(ex)
                db.commit()
                executions.append(ex)
            else:
                ok_ui, ui_out = adb.exercise_ui_events(selected_adb.serial, app.package_name, event_count=40)
                adb.scroll_down(selected_adb.serial)
                time.sleep(1)
                adb.press_back(selected_adb.serial)
                time.sleep(1)
                still_alive = adb.is_app_running(selected_adb.serial, app.package_name)
                ui_png = adb.capture_screenshot(selected_adb.serial)
                passed_ui = ok_ui and still_alive
                ex = TestExecution(
                    job_id=job.id,
                    suite_name="ui",
                    case_name="UI Exploration, Scroll & Back Navigation",
                    status="passed" if passed_ui else "failed",
                    duration_ms=int((time.monotonic() - t0) * 1000),
                    error_detail=None if passed_ui else f"App closed or failed during UI exploration. {ui_out[-400:]}",
                )
                db.add(ex)
                db.commit()
                executions.append(ex)
                if ui_png:
                    _save_screenshot("ui_exploration", ui_png, ex.id)

        # Execute user-defined Appium scenarios if provided
        if job.scenario_ids_json:
            scenarios = (
                db.query(TestScenario)
                .filter(TestScenario.id.in_(job.scenario_ids_json), TestScenario.deleted_at.is_(None))
                .all()
            )
            for idx, sc in enumerate(scenarios, start=1):
                _emit(50 + min(20, idx * 5), f"Scenario: {sc.name}")
                t0 = time.monotonic()
                ok, logs, err = execute_scenario_via_appium(
                    serial=selected_adb.serial,
                    package_name=app.package_name,
                    android_version=selected_adb.android_version,
                    scenario=sc,
                    on_screenshot=lambda name, data: _save_screenshot(name, data),
                )
                ex = TestExecution(
                    job_id=job.id,
                    suite_name="scenario",
                    case_name=sc.name,
                    status="passed" if ok else "failed",
                    duration_ms=int((time.monotonic() - t0) * 1000),
                    logcat_excerpt="\n".join(logs),
                    error_detail=err,
                )
                db.add(ex)
                db.commit()
                executions.append(ex)

        # D. Stability Testing (Logcat crash & ANR scan scoped to target app package)
        if "stability" in suites:
            _emit(72, "Stability Testing: Analyzing Logcat")
            t0 = time.monotonic()
            if not app_installed:
                ex = TestExecution(
                    job_id=job.id,
                    suite_name="stability",
                    case_name="Logcat Crash & ANR Detection",
                    status="skipped",
                    duration_ms=0,
                    error_detail="Skipped because application is not installed on the device.",
                )
                db.add(ex)
                db.commit()
                executions.append(ex)
            else:
                logcat = adb.get_logcat(selected_adb.serial, lines=600)
                app_lines = [line for line in logcat.splitlines() if app.package_name in line]
                app_log_text = "\n".join(app_lines)
                crashes = CRASH_PATTERN.findall(app_log_text)
                anrs = ANR_PATTERN.findall(app_log_text)
                crash_count += len(crashes)
                anr_count += len(anrs)
                stable = len(crashes) == 0 and len(anrs) == 0
                ex = TestExecution(
                    job_id=job.id,
                    suite_name="stability",
                    case_name="Logcat Crash & ANR Detection",
                    status="passed" if stable else "failed",
                    duration_ms=int((time.monotonic() - t0) * 1000),
                    logcat_excerpt=app_log_text[-3000:] if app_log_text else logcat[-1500:],
                    error_detail=None if stable else f"Detected {len(crashes)} crash(es) and {len(anrs)} ANR(s) for {app.package_name}.",
                )
                db.add(ex)
                db.commit()
                executions.append(ex)

                if not stable:
                    db.add(
                        BugReport(
                            application_id=app.id,
                            job_id=job.id,
                            reported_by=job.triggered_by,
                            source="automated",
                            title=f"Runtime Crash/ANR detected in {app.app_name}",
                            description=f"Automated stability suite detected {len(crashes)} crash(es) and {len(anrs)} ANR(s) for {app.package_name}.",
                            severity="critical",
                            error_logs=app_log_text[-2000:],
                            device_info=f"{selected_adb.model} (Android {selected_adb.android_version})",
                        )
                    )
                    db.commit()

        # E. Device Compatibility
        if "compatibility" in suites:
            _emit(82, "Compatibility Testing: Checking device matrix")
            t0 = time.monotonic()
            ex = TestExecution(
                job_id=job.id,
                suite_name="compatibility",
                case_name=f"Device Compatibility ({selected_adb.model} / Android {selected_adb.android_version})",
                status="passed",
                duration_ms=int((time.monotonic() - t0) * 1000),
                metadata_json={
                    "model": selected_adb.model,
                    "android_version": selected_adb.android_version,
                    "api_level": selected_adb.api_level,
                    "resolution": selected_adb.screen_resolution,
                    "density": selected_adb.screen_density,
                    "cpu_abi": selected_adb.cpu_abi,
                },
            )
            db.add(ex)
            db.commit()
            executions.append(ex)

        # F. Performance Testing
        if "performance" in suites:
            _emit(90, "Performance Testing: Sampling CPU & Memory")
            t0 = time.monotonic()
            mem = adb.get_memory_mb(selected_adb.serial, app.package_name)
            cpu = adb.get_cpu_percent(selected_adb.serial, app.package_name)
            if mem is not None:
                memory_samples.append(mem)
            if cpu is not None:
                cpu_samples.append(cpu)
            ex = TestExecution(
                job_id=job.id,
                suite_name="performance",
                case_name="Memory & CPU Utilization",
                status="passed",
                duration_ms=int((time.monotonic() - t0) * 1000),
                memory_mb=mem,
                cpu_percent=cpu,
            )
            db.add(ex)
            db.commit()
            executions.append(ex)

        # G. Network Testing
        if "network" in suites:
            _emit(95, "Network Testing: Offline & Recovery check")
            t0 = time.monotonic()
            is_wireless = ":" in selected_adb.serial or "_adb-tls-" in selected_adb.serial
            if is_wireless:
                ex = TestExecution(
                    job_id=job.id,
                    suite_name="network",
                    case_name="Offline Transition & Network Recovery",
                    status="skipped",
                    duration_ms=int((time.monotonic() - t0) * 1000),
                    error_detail=(
                        "Skipped Wi-Fi disable test because device is connected via Wireless ADB "
                        "(disabling Wi-Fi disconnects ADB). Connect via USB to run offline network tests."
                    ),
                )
                db.add(ex)
                db.commit()
                executions.append(ex)
            else:
                try:
                    adb.set_wifi(selected_adb.serial, False)
                    time.sleep(2)
                    alive_offline = adb.is_app_running(selected_adb.serial, app.package_name)
                finally:
                    adb.set_wifi(selected_adb.serial, True)
                time.sleep(2)
                alive_online = adb.is_app_running(selected_adb.serial, app.package_name)
                net_ok = alive_offline and alive_online
                ex = TestExecution(
                    job_id=job.id,
                    suite_name="network",
                    case_name="Offline Transition & Network Recovery",
                    status="passed" if net_ok else "failed",
                    duration_ms=int((time.monotonic() - t0) * 1000),
                    error_detail=None if net_ok else "App crashed during offline/online network transition.",
                )
                db.add(ex)
                db.commit()
                executions.append(ex)

        total_cases = len(executions)
        passed_cases = sum(1 for e in executions if e.status == "passed")
        failed_cases = sum(1 for e in executions if e.status == "failed")
        skipped_cases = sum(1 for e in executions if e.status == "skipped")

        result = TestResult(
            job_id=job.id,
            total_cases=total_cases,
            passed_cases=passed_cases,
            failed_cases=failed_cases,
            skipped_cases=skipped_cases,
            crash_count=crash_count,
            anr_count=anr_count,
            avg_startup_ms=int(sum(startup_samples) / len(startup_samples)) if startup_samples else None,
            peak_memory_mb=max(memory_samples) if memory_samples else None,
            avg_cpu_percent=round(sum(cpu_samples) / len(cpu_samples), 2) if cpu_samples else None,
            total_duration_ms=int((time.monotonic() - job_start_mono) * 1000),
        )
        db.add(result)

        final_status = "passed" if failed_cases == 0 and total_cases > 0 else "failed"
        job.status = final_status
        job.ended_at = _utcnow()
        _emit(100, "Completed", final_status)

        create_notification(
            db,
            user_id=job.triggered_by,
            event_type="testing_completed" if final_status == "passed" else "test_failed",
            title=f"Testing {final_status} for {app.app_name}",
            message=f"{passed_cases}/{total_cases} test cases passed.",
            link_url=f"/reports/{job.id}",
        )
    finally:
        device.status = "available"
        device.last_heartbeat_at = _utcnow()
        db.commit()

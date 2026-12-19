"""PDF and JSON test report generation from actual TestJob execution records."""

from io import BytesIO
from typing import Any, Dict

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy.orm import Session

from app.models.application import Application, ApplicationBuild
from app.models.testing import BugReport, TestDevice, TestExecution, TestJob, TestResult, TestScreenshot


def build_report_payload(db: Session, job: TestJob) -> Dict[str, Any]:
    """Assemble a complete structured report from real database records."""
    app = db.query(Application).filter(Application.id == job.application_id).first()
    build = db.query(ApplicationBuild).filter(ApplicationBuild.id == job.build_id).first() if job.build_id else None
    device = db.query(TestDevice).filter(TestDevice.id == job.device_id).first() if job.device_id else None
    result = db.query(TestResult).filter(TestResult.job_id == job.id).first()
    executions = (
        db.query(TestExecution)
        .filter(TestExecution.job_id == job.id)
        .order_by(TestExecution.id.asc())
        .all()
    )
    screenshots = (
        db.query(TestScreenshot)
        .filter(TestScreenshot.job_id == job.id)
        .order_by(TestScreenshot.id.asc())
        .all()
    )
    bugs = (
        db.query(BugReport)
        .filter(BugReport.job_id == job.id, BugReport.deleted_at.is_(None))
        .order_by(BugReport.id.asc())
        .all()
    )

    return {
        "application": {
            "id": app.id if app else None,
            "app_name": app.app_name if app else "Unknown",
            "package_name": app.package_name if app else "Unknown",
            "version_name": app.version_name if app else None,
            "version_code": app.version_code if app else None,
            "build_file": build.file_name if build else None,
            "build_sha256": build.sha256_hash if build else None,
        },
        "testing": {
            "job_id": job.id,
            "job_uid": job.job_uid,
            "status": job.status,
            "started_at": job.started_at.isoformat() if job.started_at else None,
            "ended_at": job.ended_at.isoformat() if job.ended_at else None,
            "error_message": job.error_message,
            "device": {
                "name": device.device_name if device else "Unassigned",
                "model": device.model if device else None,
                "android_version": device.android_version if device else None,
                "cpu_abi": device.cpu_abi if device else None,
                "screen_resolution": device.screen_resolution if device else None,
            },
            "summary": {
                "total_cases": result.total_cases if result else len(executions),
                "passed_cases": result.passed_cases if result else sum(1 for e in executions if e.status == "passed"),
                "failed_cases": result.failed_cases if result else sum(1 for e in executions if e.status == "failed"),
                "skipped_cases": result.skipped_cases if result else sum(1 for e in executions if e.status == "skipped"),
                "crash_count": result.crash_count if result else 0,
                "anr_count": result.anr_count if result else 0,
            },
        },
        "performance": {
            "avg_startup_ms": result.avg_startup_ms if result else None,
            "peak_memory_mb": result.peak_memory_mb if result else None,
            "avg_cpu_percent": result.avg_cpu_percent if result else None,
            "total_duration_ms": result.total_duration_ms if result else 0,
        },
        "executions": [
            {
                "id": e.id,
                "suite_name": e.suite_name,
                "case_name": e.case_name,
                "status": e.status,
                "duration_ms": e.duration_ms,
                "startup_time_ms": e.startup_time_ms,
                "memory_mb": e.memory_mb,
                "cpu_percent": e.cpu_percent,
                "error_detail": e.error_detail,
                "logcat_excerpt": e.logcat_excerpt,
            }
            for e in executions
        ],
        "bugs": [
            {
                "id": b.id,
                "title": b.title,
                "description": b.description,
                "severity": b.severity,
                "status": b.status,
                "reproduction_steps": b.reproduction_steps,
                "error_logs": b.error_logs,
                "screenshot_keys": b.screenshot_keys_json or [],
            }
            for b in bugs
        ],
        "screenshots": [
            {
                "id": s.id,
                "step_name": s.step_name,
                "storage_key": s.storage_key,
                "captured_at": s.captured_at.isoformat(),
            }
            for s in screenshots
        ],
    }


def generate_pdf_report(payload: Dict[str, Any]) -> bytes:
    """Render a professional PDF report from a verified report payload."""
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter, title="AppTestHub Test Report")
    styles = getSampleStyleSheet()
    elements = []

    app_info = payload["application"]
    test_info = payload["testing"]
    summary = test_info["summary"]
    perf = payload["performance"]

    elements.append(Paragraph("AppTestHub — Automated Android Test Report", styles["Title"]))
    elements.append(Spacer(1, 12))

    elements.append(Paragraph("1. Application Information", styles["Heading2"]))
    app_table = Table(
        [
            ["Application Name", str(app_info.get("app_name") or "-")],
            ["Package Name", str(app_info.get("package_name") or "-")],
            ["Version", f"{app_info.get('version_name') or '-'} (code: {app_info.get('version_code') or '-'})"],
            ["Build File", str(app_info.get("build_file") or "-")],
            ["SHA-256", str(app_info.get("build_sha256") or "-")],
        ],
        colWidths=[150, 380],
    )
    app_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#F3F4F6")),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#D1D5DB")),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    elements.append(app_table)
    elements.append(Spacer(1, 14))

    elements.append(Paragraph("2. Testing & Device Summary", styles["Heading2"]))
    dev = test_info["device"]
    sum_table = Table(
        [
            ["Job UID", test_info["job_uid"], "Status", test_info["status"].upper()],
            ["Device", f"{dev.get('name')} ({dev.get('model') or '-'})", "Android", str(dev.get("android_version") or "-")],
            ["Total Cases", str(summary["total_cases"]), "Passed", str(summary["passed_cases"])],
            ["Failed", str(summary["failed_cases"]), "Skipped", str(summary["skipped_cases"])],
            ["Crashes", str(summary["crash_count"]), "ANRs", str(summary["anr_count"])],
        ],
        colWidths=[100, 165, 100, 165],
    )
    sum_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#F3F4F6")),
                ("BACKGROUND", (2, 0), (2, -1), colors.HexColor("#F3F4F6")),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#D1D5DB")),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    elements.append(sum_table)
    elements.append(Spacer(1, 14))

    elements.append(Paragraph("3. Performance Metrics", styles["Heading2"]))
    perf_table = Table(
        [
            ["Avg Startup (ms)", str(perf.get("avg_startup_ms") or "-"), "Peak Memory (MB)", str(perf.get("peak_memory_mb") or "-")],
            ["Avg CPU (%)", str(perf.get("avg_cpu_percent") or "-"), "Total Duration (ms)", str(perf.get("total_duration_ms") or 0)],
        ],
        colWidths=[130, 135, 130, 135],
    )
    perf_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#F3F4F6")),
                ("BACKGROUND", (2, 0), (2, -1), colors.HexColor("#F3F4F6")),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#D1D5DB")),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    elements.append(perf_table)
    elements.append(Spacer(1, 14))

    elements.append(Paragraph("4. Test Case Executions", styles["Heading2"]))
    exec_rows = [["Suite", "Test Case", "Status", "Duration (ms)"]]
    for ex in payload["executions"]:
        exec_rows.append([ex["suite_name"], ex["case_name"], ex["status"], str(ex["duration_ms"])])
    if len(exec_rows) == 1:
        exec_rows.append(["-", "No test cases executed", "-", "0"])
    exec_table = Table(exec_rows, colWidths=[110, 250, 80, 90])
    exec_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#635BFF")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#D1D5DB")),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    elements.append(exec_table)

    if payload["bugs"]:
        elements.append(Spacer(1, 14))
        elements.append(Paragraph("5. Detected Bugs & Failures", styles["Heading2"]))
        for bug in payload["bugs"]:
            elements.append(
                Paragraph(
                    f"<b>[{bug['severity'].upper()}] {bug['title']}</b>: {bug['description']}",
                    styles["Normal"],
                )
            )
            elements.append(Spacer(1, 4))

    doc.build(elements)
    return buffer.getvalue()

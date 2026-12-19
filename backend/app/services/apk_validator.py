"""Untrusted APK/AAB validation and Android manifest metadata extraction."""

from dataclasses import dataclass, field
import hashlib
from pathlib import Path
from typing import List, Optional
import zipfile


@dataclass
class ApkValidationResult:
    valid: bool
    file_type: str
    sha256_hash: str
    file_size_bytes: int
    extracted_package_name: Optional[str] = None
    extracted_version_name: Optional[str] = None
    extracted_version_code: Optional[int] = None
    min_sdk_version: Optional[int] = None
    target_sdk_version: Optional[int] = None
    permissions: List[str] = field(default_factory=list)
    package_matches_declared: bool = False
    error: Optional[str] = None


def validate_and_parse_android_build(
    file_path: Path,
    declared_package_name: str,
    original_filename: str,
) -> ApkValidationResult:
    """
    Inspect an uploaded APK or AAB file safely without executing any code inside it.
    Verifies archive structure, extracts package & version metadata, and checks package match.
    """
    data = file_path.read_bytes()
    sha256 = hashlib.sha256(data).hexdigest()
    size_bytes = len(data)

    ext = Path(original_filename).suffix.lower()
    if ext not in {".apk", ".aab"}:
        return ApkValidationResult(
            valid=False,
            file_type=ext.lstrip(".") or "unknown",
            sha256_hash=sha256,
            file_size_bytes=size_bytes,
            error="Unsupported file extension. Only .apk and .aab files are allowed.",
        )

    file_type = ext.lstrip(".")

    if not zipfile.is_zipfile(file_path):
        return ApkValidationResult(
            valid=False,
            file_type=file_type,
            sha256_hash=sha256,
            file_size_bytes=size_bytes,
            error=f"Invalid {file_type.upper()} archive: file is not a valid ZIP container.",
        )

    with zipfile.ZipFile(file_path, "r") as zf:
        names = set(zf.namelist())
        if file_type == "apk" and "AndroidManifest.xml" not in names:
            return ApkValidationResult(
                valid=False,
                file_type=file_type,
                sha256_hash=sha256,
                file_size_bytes=size_bytes,
                error="Invalid APK: AndroidManifest.xml is missing.",
            )
        if file_type == "aab" and "base/manifest/AndroidManifest.xml" not in names:
            return ApkValidationResult(
                valid=False,
                file_type=file_type,
                sha256_hash=sha256,
                file_size_bytes=size_bytes,
                error="Invalid AAB: base/manifest/AndroidManifest.xml is missing.",
            )

    if file_type == "aab":
        # AAB uses protobuf-encoded AndroidManifest.xml; archive structure is verified.
        return ApkValidationResult(
            valid=True,
            file_type="aab",
            sha256_hash=sha256,
            file_size_bytes=size_bytes,
            package_matches_declared=False,
            error=(
                "AAB structure verified. Note: full manifest package extraction requires "
                "bundletool/Play App Signing; upload an APK for automated device installation."
            ),
        )

    # Parse APK with androguard
    try:
        from androguard.core.apk import APK

        apk = APK(str(file_path))
        extracted_pkg = apk.get_package()
        extracted_ver_name = apk.get_androidversion_name()
        raw_ver_code = apk.get_androidversion_code()
        extracted_ver_code = int(raw_ver_code) if raw_ver_code is not None else None
        raw_min_sdk = apk.get_min_sdk_version()
        min_sdk = int(raw_min_sdk) if raw_min_sdk is not None else None
        raw_target_sdk = apk.get_target_sdk_version()
        target_sdk = int(raw_target_sdk) if raw_target_sdk is not None else None
        permissions = sorted(set(apk.get_permissions() or []))

        matches = bool(extracted_pkg and extracted_pkg == declared_package_name)
        err = None if matches else (
            f"Package mismatch: declared '{declared_package_name}', "
            f"but APK AndroidManifest.xml declares '{extracted_pkg}'."
        )

        return ApkValidationResult(
            valid=matches,
            file_type="apk",
            sha256_hash=sha256,
            file_size_bytes=size_bytes,
            extracted_package_name=extracted_pkg,
            extracted_version_name=extracted_ver_name,
            extracted_version_code=extracted_ver_code,
            min_sdk_version=min_sdk,
            target_sdk_version=target_sdk,
            permissions=permissions,
            package_matches_declared=matches,
            error=err,
        )
    except Exception as exc:
        return ApkValidationResult(
            valid=False,
            file_type="apk",
            sha256_hash=sha256,
            file_size_bytes=size_bytes,
            error=f"Failed to parse APK manifest: {exc}",
        )

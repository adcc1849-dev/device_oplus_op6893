#!/usr/bin/env python3
"""Verify Nord 2 camera project identity and active sensor-to-tuning coverage."""
import argparse
import hashlib
import json
import re
import sys
from datetime import date
from pathlib import Path

PROJECT_RE = re.compile(r"(?im)^\s*Project\s*=\s*(20\d{3})\s*$")
SENSOR_RE = re.compile(
    r"(?im)^\s*sensorIdx\[\d+\]\s*=\s*0x[0-9a-f]+\s*;\s*([A-Z0-9]+)\s*;"
)
TUNING_RE = re.compile(
    r"^odm/lib64/([a-z0-9]+)_mipi_(?:raw|mono)_?\d*_tuning\.so$",
    re.IGNORECASE,
)
CAMERA_MODE_RE = re.compile(
    r"^odm/lib64/libCamera_([a-z0-9]+)mipi(?:raw|mono)(20\d{3})_",
    re.IGNORECASE,
)
ALIASES = {"gco2m1b": "gc02m1b"}

RUNTIME_TESTS = (
    "rear_photo", "rear_video", "front_photo", "front_video",
    "lens_switching", "flash", "portrait", "night", "autofocus", "stabilization",
)

def sha256_file(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()

def validate_compatibility_evidence(path, runtime_report_path, config_path, manifest_path, project,
                                    active_sensors, camera_mode_projects, allow_synthetic=False):
    errors = []
    try:
        evidence = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        return [f"camera compatibility evidence cannot be read: {error}"]
    if not isinstance(evidence, dict) or evidence.get("schema_version") != 1:
        return ["camera compatibility evidence schema_version must be 1"]
    try:
        runtime_report = json.loads(Path(runtime_report_path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        return [f"camera runtime test report cannot be read: {error}"]
    if not isinstance(runtime_report, dict) or runtime_report.get("schema_version") != 1:
        return ["camera runtime test report schema_version must be 1"]
    report_hash = evidence.get("runtime_test_report_sha256")
    try:
        if not isinstance(report_hash, str) or report_hash != sha256_file(runtime_report_path):
            errors.append("runtime_test_report_sha256 does not match the supplied runtime report")
    except OSError as error:
        errors.append(f"camera runtime test report cannot be hashed: {error}")
    if evidence.get("device_codename") != "denniz":
        errors.append("camera compatibility evidence must identify device denniz")
    if str(evidence.get("device_project_id")) != str(project):
        errors.append("camera compatibility evidence device_project_id does not match camera config")
    try:
        if evidence.get("camera_config_sha256") != sha256_file(config_path):
            errors.append("camera compatibility evidence camera_config_sha256 does not match extracted config")
    except OSError as error:
        errors.append(f"camera config cannot be hashed: {error}")
    try:
        if evidence.get("proprietary_files_sha256") != sha256_file(manifest_path):
            errors.append("camera compatibility evidence proprietary_files_sha256 does not match blob manifest")
    except OSError as error:
        errors.append(f"proprietary-files manifest cannot be hashed: {error}")
    if evidence.get("active_sensor_ids") != sorted(active_sensors):
        errors.append("camera compatibility evidence active_sensor_ids do not match CameraHWConfiguration")
    expected_projects = {
        sensor: sorted(camera_mode_projects.get(sensor, set()))
        for sensor in sorted(active_sensors)
    }
    if evidence.get("mode_library_project_ids") != expected_projects:
        errors.append("camera compatibility evidence mode_library_project_ids do not match proprietary blob tags")
    physical = evidence.get("physical_sensor_ids")
    if (not isinstance(physical, dict)
            or set(physical) != set(active_sensors)
            or not all(isinstance(value, str) and value.strip() for value in physical.values())):
        errors.append("camera compatibility evidence must record a physical sensor ID for every active sensor")
    if evidence.get("tested_on_device") is not True:
        errors.append("camera compatibility evidence must confirm on-device testing")
    if runtime_report.get("tested_on_device") is not True:
        errors.append("camera runtime report must confirm on-device testing")
    for field in ("device_codename", "tested_build_fingerprint", "physical_sensor_ids",
                  "runtime_tests", "reviewed_on", "cross_project_compatibility_confirmed",
                  "compatibility_reference"):
        if evidence.get(field) != runtime_report.get(field):
            errors.append(f"camera compatibility evidence {field} does not match runtime report")
    if not isinstance(evidence.get("tested_build_fingerprint"), str) or not evidence["tested_build_fingerprint"].strip():
        errors.append("camera compatibility evidence must identify the tested AETHER build fingerprint")
    if not allow_synthetic:
        for field in ("tested_build_fingerprint", "compatibility_reference"):
            value = evidence.get(field)
            if isinstance(value, str) and re.search(r"synthetic|fixture|placeholder|example", value, re.I):
                errors.append(f"camera {field} contains synthetic or placeholder evidence")
    report_hash = evidence.get("runtime_test_report_sha256")
    if not isinstance(report_hash, str) or not re.fullmatch(r"[0-9a-f]{64}", report_hash):
        errors.append("runtime_test_report_sha256 must be a 64-character lowercase SHA-256")
    tests = evidence.get("runtime_tests")
    if not isinstance(tests, dict):
        errors.append("camera compatibility evidence must include runtime_tests")
    else:
        for test in RUNTIME_TESTS:
            if tests.get(test) != "passed":
                errors.append(f"camera runtime test {test} is not marked passed")
    reviewed_on = evidence.get("reviewed_on")
    if not isinstance(reviewed_on, str) or not re.fullmatch(r"\\d{4}-\\d{2}-\\d{2}", reviewed_on):
        errors.append("camera compatibility evidence reviewed_on must use YYYY-MM-DD format")
    else:
        try:
            reviewed = date.fromisoformat(reviewed_on)
            age_days = (date.today() - reviewed).days
            if age_days < 0 or age_days > 180:
                errors.append("camera compatibility evidence review must not be future-dated or older than 180 days")
        except ValueError:
            errors.append("camera compatibility evidence reviewed_on must use YYYY-MM-DD format")
    compatibility_reference = evidence.get("compatibility_reference")
    if compatibility_reference is not None and (
        not isinstance(compatibility_reference, str)
        or not compatibility_reference.startswith("https://")
    ):
        errors.append("camera compatibility_reference must be an HTTPS source")
    has_cross_project = any(
        project_id != str(project)
        for ids in expected_projects.values()
        for project_id in ids
    )
    if has_cross_project:
        if evidence.get("cross_project_compatibility_confirmed") is not True:
            errors.append("cross-project camera mode libraries require explicit compatibility confirmation")
        if not isinstance(evidence.get("compatibility_reference"), str) or not evidence["compatibility_reference"].strip():
            errors.append("cross-project camera libraries require a concrete compatibility reference")
    return errors

def normalize(name):
    value = name.lower()
    return ALIASES.get(value, value)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("proprietary_files", nargs="?", default="proprietary-files.txt")
    parser.add_argument("--camera-config", required=True,
                        help="extracted ODM CameraHWConfiguration.config")
    parser.add_argument("--expected-device-project", default="20827")
    parser.add_argument("--compatibility-evidence", type=Path)
    parser.add_argument("--runtime-test-report", type=Path)
    parser.add_argument("--allow-synthetic-evidence", action="store_true",
                        help="CI-only: allow clearly marked synthetic fixtures; never pass this for a device release")
    parser.add_argument("--release", action="store_true")
    args = parser.parse_args()

    manifest = Path(args.proprietary_files).read_text(encoding="utf-8").splitlines()
    config_path = Path(args.camera_config)
    blockers = []
    if not config_path.is_file():
        config_text = ""
        blockers.append(f"camera configuration is missing: {config_path}")
    else:
        config_text = config_path.read_text(encoding="utf-8", errors="replace")

    project_match = PROJECT_RE.search(config_text)
    project = project_match.group(1) if project_match else None
    if project != args.expected_device_project:
        blockers.append(
            f"camera configuration project is {project or '<missing>'}, expected {args.expected_device_project}"
        )

    active_sensors = {normalize(name) for name in SENSOR_RE.findall(config_text)}
    if not active_sensors:
        blockers.append("camera configuration has no sensorIdx entries")

    tuning_sensors = set()
    tuning_projects = {}
    camera_mode_sensors = set()
    camera_mode_projects = {}
    for raw in manifest:
        path = raw.split("|", 1)[0].strip()
        match = TUNING_RE.match(path)
        if match:
            sensor = normalize(match.group(1))
            tuning_sensors.add(sensor)
            project_ids = re.findall(r"(?<!\d)(20\d{3})(?!\d)", path)
            tuning_projects.setdefault(sensor, set()).update(project_ids)
        mode_match = CAMERA_MODE_RE.match(path)
        if mode_match:
            sensor = normalize(mode_match.group(1))
            camera_mode_sensors.add(sensor)
            camera_mode_projects.setdefault(sensor, set()).add(mode_match.group(2))

    missing = sorted(active_sensors - tuning_sensors)
    extra = sorted(tuning_sensors - active_sensors)
    missing_modes = sorted(active_sensors - camera_mode_sensors)
    extra_modes = sorted(camera_mode_sensors - active_sensors)
    if missing:
        blockers.append("active camera sensors lack matching ODM tuning blobs: " + ", ".join(missing))
    if missing_modes:
        blockers.append("active camera sensors lack sensor-specific mode libraries: " + ", ".join(missing_modes))

    print(f"Device camera project: {project or '<missing>'}")
    print("Active camera sensors: " + (", ".join(sorted(active_sensors)) or "<none>"))
    print("ODM tuning sensors: " + (", ".join(sorted(tuning_sensors)) or "<none>"))
    print("Camera mode-library sensors: " + (", ".join(sorted(camera_mode_sensors)) or "<none>"))
    print("Camera mode-library tags: " + (", ".join(
        f"{sensor}={'+'.join(sorted(ids))}"
        for sensor, ids in sorted(camera_mode_projects.items())
    ) or "<none>"))
    print("Tuning-family tags: " + (", ".join(
        f"{sensor}={'+'.join(sorted(ids)) or 'untagged'}"
        for sensor, ids in sorted(tuning_projects.items())
    ) or "<none>"))
    if extra:
        print("[REVIEW] ODM tuning blobs not referenced by CameraHWConfiguration sensorIdx: " + ", ".join(extra))
        print("[INFO] Confirm these are unused alternatives before removing them; do not prune proprietary blobs by filename alone.")
    if extra_modes:
        print("[REVIEW] Sensor-specific camera mode libraries not referenced by CameraHWConfiguration sensorIdx: " + ", ".join(extra_modes))
    if not missing and not missing_modes and active_sensors:
        print("[PASS] Every active camera sensor has both an ODM tuning blob and sensor-specific mode libraries.")
    if args.compatibility_evidence or args.runtime_test_report:
        if args.compatibility_evidence is None or args.runtime_test_report is None:
            blockers.append("camera release evidence requires both compatibility JSON and runtime test report files")
        else:
            evidence_errors = validate_compatibility_evidence(
                args.compatibility_evidence, args.runtime_test_report, config_path,
                Path(args.proprietary_files), project, active_sensors, camera_mode_projects,
                allow_synthetic=args.allow_synthetic_evidence
            )
            blockers.extend(evidence_errors)
            if not evidence_errors:
                print("[PASS] Camera compatibility evidence validated against config, blob manifest and runtime report.")
    elif args.release:
        blockers.append("release mode requires on-device camera compatibility evidence and runtime test report")
    else:
        print("[REVIEW] On-device sensor identity, cross-project blob compatibility and runtime camera test evidence are still required.")
    for blocker in blockers:
        print("[BLOCKER] " + blocker)
    if args.release and blockers:
        return 1
    return 0

if __name__ == "__main__":
    sys.exit(main())

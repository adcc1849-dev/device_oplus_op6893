#!/usr/bin/env python3
"""Verify Nord 2 camera project identity and active sensor-to-tuning coverage."""
import argparse
import re
import sys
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

def normalize(name):
    value = name.lower()
    return ALIASES.get(value, value)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("proprietary_files", nargs="?", default="proprietary-files.txt")
    parser.add_argument("--camera-config", required=True,
                        help="extracted ODM CameraHWConfiguration.config")
    parser.add_argument("--expected-device-project", default="20827")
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
    for blocker in blockers:
        print("[BLOCKER] " + blocker)
    if args.release and blockers:
        return 1
    return 0

if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Review sensor-specific ODM camera blob provenance without assuming project IDs equal device IDs."""
import argparse
import re
import sys
from pathlib import Path

PROJECT_RE = re.compile(r"(?<!\d)(20\d{3})(?!\d)")
CAMERA_BLOB_RE = re.compile(
    r"^odm/lib64/(?:[^/]*_mipi_raw_?20\d{3}_tuning\.so|libCamera_[^/]*20\d{3}_[^/]+\.so)$",
    re.IGNORECASE,
)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("proprietary_files", nargs="?", default="proprietary-files.txt")
    parser.add_argument("--camera-config", help="optional extracted CameraHWConfiguration.config")
    parser.add_argument("--expected-device-project", default="20827")
    parser.add_argument("--release", action="store_true")
    args = parser.parse_args()

    lines = Path(args.proprietary_files).read_text(encoding="utf-8").splitlines()
    config_project = None
    if args.camera_config and Path(args.camera_config).is_file():
        config_text = Path(args.camera_config).read_text(encoding="utf-8", errors="replace")
        match = re.search(r"(?im)^\s*Project\s*=\s*(20\d{3})\s*$", config_text)
        if match:
            config_project = match.group(1)

    project_counts = {}
    camera_entries = 0
    for number, raw in enumerate(lines, 1):
        path = raw.split("|", 1)[0].strip()
        if not CAMERA_BLOB_RE.match(path):
            continue
        camera_entries += 1
        ids = sorted(set(PROJECT_RE.findall(path)))
        for project in ids:
            project_counts[project] = project_counts.get(project, 0) + 1

    print(f"Sensor-specific ODM camera blobs: {camera_entries}")
    print(f"Expected device project ID: {args.expected_device_project}")
    print(f"CameraHWConfiguration.config project: {config_project or '<not available in source checkout>'}")
    print("Sensor tuning project tags: " + (
        ", ".join(f"{key} ({count} blobs)" for key, count in sorted(project_counts.items()))
        or "<none>"
    ))
    if config_project == args.expected_device_project:
        print("[PASS] Extracted camera configuration identifies the expected Nord 2 project.")
    elif config_project is None:
        print("[REVIEW] Extracted camera configuration was not supplied or has no Project field.")
    else:
        print(f"[BLOCKER] Extracted camera configuration project {config_project} does not match expected device project.")

    if project_counts:
        print("[REVIEW] Sensor tuning blobs use project-tagged filenames. These tags can identify per-sensor tuning families and must not be treated as the handset project ID.")
        print("[INFO] Confirm each sensor ID, module, driver, tuning family, firmware and camera HAL mapping against a clean DN2101/20827 extraction.")
    else:
        print("[REVIEW] No project-tagged sensor-specific ODM camera blobs were identified.")

    unresolved = config_project != args.expected_device_project or not project_counts
    if args.release and unresolved:
        print("[BLOCKER] Camera provenance mapping is incomplete.")
        return 1
    return 0

if __name__ == "__main__":
    sys.exit(main())

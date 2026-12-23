#!/usr/bin/env python3
"""Audit camera blob provenance; project-ID differences are review blockers, not proof of incompatibility."""
import argparse
import re
import sys
from pathlib import Path

PROJECT_RE = re.compile(r"(?<!\d)(20\d{3})(?!\d)")
CAMERA_RE = re.compile(r"camera|mipi_raw|tuning|lib3a|sensor", re.IGNORECASE)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("proprietary_files", nargs="?", default="proprietary-files.txt")
    parser.add_argument("--expected-project-id", default="20827")
    parser.add_argument("--release", action="store_true")
    args = parser.parse_args()
    lines = Path(args.proprietary_files).read_text(encoding="utf-8").splitlines()
    source = "unspecified"
    project_counts = {}
    camera_entries = 0
    warnings = []
    for number, raw in enumerate(lines, 1):
        line = raw.strip()
        if line.startswith("#"):
            if re.search(r"camera|lib3a|sensor", line, re.IGNORECASE):
                source = line.lstrip("# ").strip()
            continue
        if not line or not CAMERA_RE.search(line):
            continue
        camera_entries += 1
        ids = sorted(set(PROJECT_RE.findall(line)))
        for project in ids:
            project_counts[project] = project_counts.get(project, 0) + 1
            if project != args.expected_project_id:
                warnings.append((number, project, source, line))
    print(f"Camera-related proprietary entries: {camera_entries}")
    print(f"Expected Nord 2 project ID: {args.expected_project_id}")
    print("Project IDs found: " + (", ".join(f"{k} ({v} entries)" for k, v in sorted(project_counts.items())) or "<none>"))
    if warnings:
        print(f"[REVIEW] {len(warnings)} camera entries reference a different project ID.")
        for number, project, source, line in warnings[:20]:
            print(f"  line {number}: project {project}; source={source}; entry={line}")
        if len(warnings) > 20:
            print(f"  ... {len(warnings) - 20} additional entries omitted")
        print("[INFO] A project-ID mismatch is not proof of sensor incompatibility. Verify physical sensor IDs, HAL metadata, tuning provenance and matching firmware before release.")
    else:
        print("[PASS] No foreign project IDs detected in camera-related paths.")
    if args.release and warnings:
        print("[BLOCKER] Camera provenance mapping is incomplete.")
        return 1
    return 0

if __name__ == "__main__":
    sys.exit(main())

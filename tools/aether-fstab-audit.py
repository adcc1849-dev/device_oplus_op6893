#!/usr/bin/env python3
"""Static fstab audit for duplicate mounts and malformed fs_mgr option lists.

This is a source hygiene check only. It cannot determine the correct filesystem
or partition map; resolve reported conflicts against device-derived A.20 data.
"""
import argparse
import sys
from collections import defaultdict
from pathlib import Path


def parse_fstab(path):
    entries = []
    errors = []
    for number, raw in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        fields = line.split()
        if len(fields) != 6:
            errors.append(f"line {number}: expected 6 fields, found {len(fields)}")
            continue
        source, mount_point, fs_type, mount_options, fs_mgr_flags, *_ = fields
        entries.append({
            "line": number, "source": source, "mount": mount_point,
            "type": fs_type, "mount_options": mount_options,
            "fs_mgr_flags": fs_mgr_flags,
        })
        if any(not token for token in fs_mgr_flags.split(",")):
            errors.append(f"line {number}: empty fs_mgr flag in {fs_mgr_flags!r}")
        if any(not token for token in mount_options.split(",")):
            errors.append(f"line {number}: empty mount option in {mount_options!r}")
    return entries, errors


def audit(entries, errors):
    findings = list(errors)
    by_mount = defaultdict(list)
    by_source_mount = defaultdict(list)
    for entry in entries:
        by_mount[entry["mount"]].append(entry)
        by_source_mount[(entry["source"], entry["mount"])].append(entry)

    for mount, group in sorted(by_mount.items()):
        if len(group) > 1:
            variants = sorted({(item["source"], item["type"]) for item in group})
            lines = ", ".join(str(item["line"]) for item in group)
            if len(variants) > 1:
                findings.append(
                    f"duplicate mount point {mount!r} has competing source/filesystem "
                    f"definitions on lines {lines}: {variants!r}"
                )
            else:
                findings.append(
                    f"duplicate identical mount definition for {mount!r} on lines {lines}"
                )

    for (source, mount), group in sorted(by_source_mount.items()):
        if len(group) > 1 and len({item["type"] for item in group}) == 1:
            # Already reported as a duplicate mount; this detail catches source reuse.
            pass
    return findings


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fstab")
    parser.add_argument("--report-only", action="store_true",
                        help="print blockers without failing (for evidence-gathering CI)")
    args = parser.parse_args()
    entries, errors = parse_fstab(args.fstab)
    findings = audit(entries, errors)
    print(f"AETHER fstab static audit: {len(entries)} entries")
    if findings:
        for finding in findings:
            print(f"[BLOCKER] {finding}")
    else:
        print("[PASS] No duplicate mount definitions or malformed option lists found.")
    print("[INFO] This audit does not validate filesystem choice, partition names, sizes, or A.20 compatibility.")
    return 0 if args.report_only or not findings else 1


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Audit hard-coded recovery/OTA image writes against source and device evidence.

This is a static guardrail. An fstab reference is not proof that a partition
exists on a particular handset; --release requires a separately captured
partition inventory for the exact device.
"""
import argparse
import re
import sys
from pathlib import Path

WRITE_RE = re.compile(
    r'AddImage\\s*\\(\\s*info\\s*,\\s*"([^"]+)"\\s*,\\s*"([^"]+)"\\s*,\\s*incremental\\s*\\)'
)
BY_NAME_RE = re.compile(r"/dev/block/by-name/([A-Za-z0-9_]+)")
AVB_RE = re.compile(r"\\bavb(?:=([A-Za-z0-9_]+))?\\b")


def read_inventory(path):
    names = set()
    for raw in Path(path).read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if ":" in line:
            key, value = line.split(":", 1)
            if key.strip() in {"partition", "partition-name", "partition-size"}:
                line = value.strip().split()[0] if value.strip() else ""
        token = line.split()[0] if line else ""
        token = token.removeprefix("/dev/block/by-name/")
        if token and re.fullmatch(r"[A-Za-z0-9_]+", token):
            names.add(token)
    return names


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("releasetools", type=Path)
    parser.add_argument("fstab", type=Path)
    parser.add_argument("--partition-inventory", type=Path)
    parser.add_argument("--release", action="store_true")
    args = parser.parse_args()

    source = args.releasetools.read_text(encoding="utf-8")
    fstab = args.fstab.read_text(encoding="utf-8")
    writes = WRITE_RE.findall(source)
    if not writes:
        print("[BLOCKER] No literal AddImage() destinations could be parsed")
        return 2

    declared = set(BY_NAME_RE.findall(fstab))
    avb_refs = {value for value in AVB_RE.findall(fstab) if value}
    inventory = read_inventory(args.partition_inventory) if args.partition_inventory else None
    blockers = 0
    print("AETHER recovery/OTA partition audit")
    print(f"  OTA image writes: {len(writes)}")
    print(f"  fstab by-name declarations: {', '.join(sorted(declared)) or '<none>'}")
    print(f"  fstab AVB chain references: {', '.join(sorted(avb_refs)) or '<none>'}")

    for image, destination in writes:
        match = BY_NAME_RE.search(destination)
        if not match:
            print(f"[BLOCKER] {image}: unsupported destination syntax {destination}")
            blockers += 1
            continue
        partition = match.group(1)
        fstab_state = "direct fstab by-name entry" if partition in declared else (
            "AVB chain reference only" if partition in avb_refs else "no fstab reference"
        )
        if inventory is None:
            print(f"[UNVERIFIED] {image} -> {partition}: {fstab_state}; no device partition inventory supplied")
            blockers += 1
        elif partition not in inventory:
            print(f"[BLOCKER] {image} -> {partition}: absent from supplied device partition inventory")
            blockers += 1
        else:
            print(f"[DEVICE-INVENTORY MATCH] {image} -> {partition}; fstab: {fstab_state}")

    if "OTA_InstallEnd(info, True)" not in source or "OTA_InstallEnd(info, False)" not in source:
        print("[BLOCKER] Full and incremental OTA hooks were not both found")
        blockers += 1
    if "Patching {} image unconditionally" not in source:
        print("[BLOCKER] Unconditional image-write behavior could not be identified")
        blockers += 1

    if args.release and (inventory is None or blockers):
        print(f"[BLOCKER] OTA release validation failed ({blockers} unresolved item(s))")
        return 1
    if blockers:
        print(f"[REVIEW] {blockers} partition destination(s) remain unverified")
        return 0
    print("All OTA image destinations match the supplied device partition inventory.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Build a privacy-preserving Nord 2 partition inventory from fastboot and lpdump captures."""
import argparse
import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

PARTITION_SIZE_RE = re.compile(
    r"partition-size:([A-Za-z0-9_]+):?\s*(0x[0-9a-fA-F]+|[0-9]+)", re.IGNORECASE
)
FASTBOOT_VAR_RE = re.compile(
    r"^\s*(?:\([^)]*\)\s*)?([A-Za-z0-9_-]+):\s*(.*?)\s*$"
)
NAME_RE = re.compile(r"^\s*Name:\s*([A-Za-z0-9_]+)\s*$")
BLOCK_DEVICE_RE = re.compile(r"^\s*Partition name:\s*([A-Za-z0-9_]+)\s*$")
GROUP_SIZE_RE = re.compile(r"^\s*Maximum size:\s*([0-9]+)\s+bytes\s*$", re.IGNORECASE)

REQUIRED_DIRECT = {
    "boot", "recovery", "dtbo", "vbmeta", "vbmeta_system",
    "vbmeta_vendor", "super", "userdata", "metadata", "misc",
}
REQUIRED_LOGICAL = {"system", "system_ext", "vendor", "product", "odm"}

def sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()

def parse_fastboot(path):
    text = Path(path).read_text(encoding="utf-8", errors="replace")
    sizes = {}
    variables = {}
    for line in text.splitlines():
        match = PARTITION_SIZE_RE.search(line)
        if match:
            try:
                name, size = match.group(1), int(match.group(2), 0)
                if name in sizes and sizes[name] != size:
                    sizes[name] = 0
                else:
                    sizes[name] = size
            except ValueError:
                pass
            continue
        match = FASTBOOT_VAR_RE.match(line)
        if match:
            key, value = match.groups()
            key = key.strip().lower()
            value = value.strip().strip("'\"")
            if key in {"product", "unlocked", "secure", "current-slot", "version-bootloader", "is-userspace"}:
                variables[key] = value
    return sizes, variables

def parse_lpdump(path):
    text = Path(path).read_text(encoding="utf-8", errors="replace")
    logical = set()
    block_devices = set()
    block_device_sizes = {}
    group_sizes = {}
    section = ""
    current_device = None
    current_group = None
    for line in text.splitlines():
        normalized = line.strip().lower()
        if normalized.startswith("partition table"):
            section = "partitions"
            current_device = None
            continue
        if normalized.startswith("group table"):
            section = "groups"
            current_device = None
            current_group = None
            continue
        if normalized.startswith("block device table"):
            section = "block_devices"
            current_device = None
            current_group = None
            continue
        if section == "partitions":
            match = NAME_RE.match(line)
            if match:
                logical.add(match.group(1))
        if section == "groups":
            match = NAME_RE.match(line)
            if match:
                current_group = match.group(1)
                continue
            size_match = GROUP_SIZE_RE.match(line)
            if current_group and size_match:
                size = int(size_match.group(1))
                if current_group in group_sizes and group_sizes[current_group] != size:
                    group_sizes[current_group] = 0
                else:
                    group_sizes[current_group] = size
        if section == "block_devices":
            match = BLOCK_DEVICE_RE.match(line)
            if match:
                current_device = match.group(1)
                block_devices.add(current_device)
                continue
            size_match = re.match(r"^\s*Size:\s*([0-9]+)\s+bytes\s*$", line, re.IGNORECASE)
            if current_device and size_match:
                size = int(size_match.group(1))
                if current_device in block_device_sizes and block_device_sizes[current_device] != size:
                    block_device_sizes[current_device] = 0
                else:
                    block_device_sizes[current_device] = size
    return logical, block_devices, block_device_sizes, group_sizes

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fastboot", required=True, type=Path,
                        help="saved output from fastboot getvar all")
    parser.add_argument("--lpdump", required=True, type=Path,
                        help="saved output from lpdump for the active super metadata")
    parser.add_argument("--expected-product", default="oplus6893")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    for path in (args.fastboot, args.lpdump):
        if not path.is_file():
            print(f"[BLOCKER] evidence file is missing: {path}", file=sys.stderr)
            return 2

    sizes, variables = parse_fastboot(args.fastboot)
    logical, block_devices, block_device_sizes, group_sizes = parse_lpdump(args.lpdump)
    direct = set(sizes) | block_devices
    current_slot = (variables.get("current-slot", "").strip().lower() or "none")
    slot_partitions = sorted(name for name in direct if re.search(r"_[ab]$", name, re.IGNORECASE))
    slot_value = current_slot.lower()
    slot_topology = "a/b" if slot_value in {"a", "b", "_a", "_b"} or slot_partitions else "a-only"
    invalid_sizes = sorted(name for name, size in sizes.items() if size <= 0)
    missing_direct = sorted(REQUIRED_DIRECT - direct)
    missing_logical = sorted(REQUIRED_LOGICAL - logical)
    blockers = []
    product = variables.get("product")
    if product != args.expected_product:
        blockers.append(
            f"fastboot product is {product or '<missing>'}; expected {args.expected_product}"
        )
    if variables.get("unlocked", "").lower() not in {"yes", "true", "1"}:
        blockers.append("bootloader does not report unlocked=yes")
    if variables.get("secure", "").lower() not in {"yes", "true", "1"}:
        blockers.append("bootloader does not report secure=yes")
    if variables.get("is-userspace", "").lower() not in {"no", "false", "0"}:
        blockers.append("fastboot evidence must come from bootloader fastboot (is-userspace=no), not fastbootd")
    if slot_topology != "a-only":
        blockers.append("device reports A/B slot topology but this device tree is configured for recovery-based non-A/B OTA")
    if slot_value not in {"none", "n/a", "not-applicable", "a", "b", "_a", "_b"}:
        blockers.append("fastboot current-slot value is unrecognized: " + current_slot)
    current_slot = variables.get("current-slot")
    if current_slot is None:
        blockers.append("fastboot current-slot state is missing; capture an explicit getvar current-slot response")
    elif current_slot.lower() not in {"none", "n/a", "not-applicable"}:
        blockers.append(
            f"device reports current-slot={current_slot}; reconcile A/B layout with AB_OTA_UPDATER before OTA release"
        )
    if invalid_sizes:
        blockers.append("partition sizes must be positive for: " + ", ".join(invalid_sizes))
    if missing_direct:
        blockers.append("missing direct partitions: " + ", ".join(missing_direct))
    if missing_logical:
        blockers.append("missing logical partitions: " + ", ".join(missing_logical))
    if "super" not in block_devices:
        blockers.append("lpdump does not identify the super block device")
    if block_device_sizes.get("super", 0) <= 0:
        blockers.append("lpdump does not provide a positive byte size for the super block device")
    if "super" in sizes and block_device_sizes.get("super") != sizes["super"]:
        blockers.append("fastboot super partition size does not match the lpdump super block-device size")
    if group_sizes.get("main", 0) <= 0:
        blockers.append("lpdump does not provide a positive maximum size for the main logical partition group")
    elif group_sizes["main"] > block_device_sizes.get("super", 0):
        blockers.append("main logical partition group maximum exceeds the super block-device size")

    inventory = {
        "schema_version": 2,
        "device_codename": "denniz",
        "fastboot_product": product,
        "bootloader_unlocked": variables.get("unlocked"),
        "bootloader_secure": variables.get("secure"),
        "fastboot_is_userspace": variables.get("is-userspace"),
        "current_slot": current_slot,
        "slot_topology": slot_topology,
        "bootloader_version": variables.get("version-bootloader"),
        "direct_partitions": sorted(direct),
        "partition_sizes_bytes": dict(sorted(sizes.items())),
        "logical_partitions": sorted(logical),
        "logical_partition_group_sizes_bytes": dict(sorted(group_sizes.items())),
        "super_block_devices": sorted(block_devices),
        "super_block_device_sizes_bytes": dict(sorted(block_device_sizes.items())),
        "required_direct_partitions": sorted(REQUIRED_DIRECT),
        "required_logical_partitions": sorted(REQUIRED_LOGICAL),
        "evidence_sha256": {
            "fastboot_getvar_all": sha256(args.fastboot),
            "lpdump": sha256(args.lpdump),
        },
        "captured_at_utc": datetime.now(timezone.utc).isoformat(),
        "release_ready": not blockers,
    }

    print("AETHER Nord 2 partition inventory")
    print(f"  fastboot product: {product or '<missing>'}")
    print(f"  bootloader unlocked: {variables.get('unlocked', '<missing>')}")
    print(f"  direct partitions found: {len(direct)}")
    print(f"  logical partitions found: {len(logical)}")
    for blocker in blockers:
        print("[BLOCKER] " + blocker)
    if not blockers:
        print("[PASS] Required direct and logical partitions are present in the captured device evidence.")

    rendered = json.dumps(inventory, indent=2, sort_keys=True) + "\n"
    if args.output:
        args.output.write_text(rendered, encoding="utf-8")
        print(f"  inventory JSON written: {args.output}")
    else:
        print(rendered, end="")
    return 1 if blockers else 0

if __name__ == "__main__":
    sys.exit(main())

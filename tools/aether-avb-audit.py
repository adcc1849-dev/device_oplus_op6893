#!/usr/bin/env python3
"""Static AVB configuration audit for AETHER; not a bootloader trust test."""
import argparse
import re
import sys
from pathlib import Path

def read_make_vars(path):
    text = Path(path).read_text(encoding="utf-8")
    logical = re.sub(r"\\\n[ \t]*", " ", text)
    values = {}
    for line in logical.splitlines():
                match = re.match(r"^\s*(BOARD_AVB_[A-Z0-9_]+)\s*(::=|:=|\+=|\?=|=)\s*(.*?)\s*(?:#.*)?$", line)
        if match:
            key, operator, value = match.groups()
            if operator == "?=" and key in values:
                continue
            if operator == "+=":
                values[key] = (values.get(key, "") + " " + value).strip()
            else:
                # Static audit: do not evaluate recursive Make expressions.
                values[key] = value
    return values

def audit_values(values):
    blockers = []
    required = ("BOARD_AVB_ENABLE",)
    for key in required:
        if values.get(key) != "true":
            blockers.append(f"{key} must be true (found {values.get(key)!r})")
    flags = values.get("BOARD_AVB_MAKE_VBMETA_IMAGE_ARGS", "")
    if re.search(r"(?:^|\s)--flags(?:=|\s+)3(?:\s|$)", flags):
        blockers.append("AVB flags 3 disable hashtree and verification")
    for key, value in sorted(values.items()):
        if "KEY_PATH" in key and "external/avb/test/data/" in value:
            blockers.append(f"{key} uses an AOSP test key")
    if not values.get("BOARD_AVB_KEY_PATH"):
        blockers.append("BOARD_AVB_KEY_PATH is unset; platform may use its test-key fallback")
    supported_algorithms = {
        "SHA256_RSA2048", "SHA256_RSA4096", "SHA256_RSA8192",
        "SHA512_RSA2048", "SHA512_RSA4096", "SHA512_RSA8192",
    }
    for prefix in ("", "RECOVERY_", "VBMETA_SYSTEM_", "VBMETA_VENDOR_"):
        key_name = "BOARD_AVB_" + prefix + "KEY_PATH"
        algorithm_name = "BOARD_AVB_" + prefix + "ALGORITHM"
        if values.get(key_name) and values.get(algorithm_name) not in supported_algorithms:
            blockers.append(
                f"{algorithm_name} must name a supported explicit AVB signing algorithm"
            )
    if values.get("BOARD_AVB_KEY_PATH") and values.get("BOARD_AVB_ALGORITHM") not in supported_algorithms:
        blockers.append("BOARD_AVB_ALGORITHM must name a supported explicit top-level AVB signing algorithm")
    for prefix in ("", "RECOVERY_", "VBMETA_SYSTEM_", "VBMETA_VENDOR_"):
        index_key = "BOARD_AVB_" + prefix + "ROLLBACK_INDEX"
        location_key = "BOARD_AVB_" + prefix + "ROLLBACK_INDEX_LOCATION"
        for key in (index_key, location_key):
            value = values.get(key, "")
            if not value.isdigit():
                blockers.append(f"{key} must be explicitly configured as a literal non-negative integer")
    locations = {}
    for key, value in values.items():
        if key.endswith("_ROLLBACK_INDEX_LOCATION"):
            if not value.isdigit():
                blockers.append(f"{key} is not a literal numeric rollback location")
            else:
                locations.setdefault(value, []).append(key)
    for location, keys in locations.items():
        if len(keys) > 1:
            blockers.append(f"rollback index location {location} is reused by {', '.join(sorted(keys))}")
    return blockers

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("board_config", nargs="?", default="BoardConfig.mk")
    parser.add_argument("--release", action="store_true",
                        help="fail if any known release blocker remains")
    args = parser.parse_args()
    values = read_make_vars(args.board_config)
    blockers = audit_values(values)
    locations = {
        key: value for key, value in values.items()
        if key.endswith("_ROLLBACK_INDEX_LOCATION")
    }
    print("AETHER AVB static audit")
    print(f"  BOARD_AVB_ENABLE: {values.get('BOARD_AVB_ENABLE', '<unset>')}")
    print(f"  top-level key: {values.get('BOARD_AVB_KEY_PATH', '<unset>')}")
    print(f"  top-level algorithm: {values.get('BOARD_AVB_ALGORITHM', '<unset>')}")
    print("  rollback locations: " + (", ".join(
        f"{key}={value}" for key, value in sorted(locations.items())
    ) if locations else "<none>"))
    if blockers:
        for item in blockers:
            print(f"[BLOCKER] {item}")
    else:
        print("[PASS] No known static AVB configuration blockers detected.")
    print("[INFO] This script cannot establish the Nord 2 bootloader trust anchor, verify built descriptors, or validate bootability.")
    return 1 if args.release and blockers else 0

if __name__ == "__main__":
    sys.exit(main())

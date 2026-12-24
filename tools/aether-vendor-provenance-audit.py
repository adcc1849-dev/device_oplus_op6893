#!/usr/bin/env python3
"""Audit pinned MT6893 vendor source and DN2101 A.20 extraction provenance."""
import argparse
import datetime as dt
import json
import re
import subprocess
import sys
from pathlib import Path

EXPECTED_VENDOR_REPO = "Evolution-X-Devices/vendor_oplus_op6893"
EXPECTED_VENDOR_BRANCH = "bka"
EXPECTED_VENDOR_COMMIT = "bd964ff80aa2f3848276d44b9e87ac63ed3c66ce"
EXPECTED_DEVICE = "DN2101"
EXPECTED_PROJECT = "20827"
EXPECTED_BUILD = "DN2101_11_A.20"


def load_json(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise ValueError(f"cannot read JSON {path}: {error}") from error


def validate_manifest_header(path):
    try:
        lines = Path(path).read_text(encoding="utf-8").splitlines()
    except OSError as error:
        return [f"cannot read proprietary blob manifest {path}: {error}"]
    header = next((line.lstrip("# ").strip() for line in lines
                   if line.strip()), "")
    match = re.search(r"(DN2101_11_[A-Z]\\.\\d+[^ ]*)", header)
    if not match:
        return ["proprietary-files.txt does not declare a verifiable DN2101 firmware source"]
    source_build = match.group(1)
    if source_build != EXPECTED_BUILD:
        return [f"proprietary-files.txt declares common blob source {source_build}, not target {EXPECTED_BUILD}"]
    return []


def validate_provenance(data):
    errors = []
    if not isinstance(data, dict) or data.get("schema_version") != 1:
        return ["provenance schema_version must be 1"]
    expected = {
        "device_model": EXPECTED_DEVICE,
        "project_id": EXPECTED_PROJECT,
        "firmware_build": EXPECTED_BUILD,
        "vendor_repository": EXPECTED_VENDOR_REPO,
        "vendor_commit": EXPECTED_VENDOR_COMMIT,
    }
    for key, value in expected.items():
        if data.get(key) != value:
            errors.append(f"{key} must equal {value}")
    if data.get("extraction_verified") is not True:
        errors.append("extraction_verified must be true")
    for key in ("stock_ota_sha256", "extraction_manifest_sha256", "blob_inventory_sha256"):
        value = data.get(key)
        if not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{64}", value):
            errors.append(f"{key} must be a lowercase SHA-256 digest")
    extracted = data.get("extracted_from_firmware")
    if extracted != EXPECTED_BUILD:
        errors.append(f"extracted_from_firmware must equal {EXPECTED_BUILD}")
    reviewed = data.get("verified_on")
    if not isinstance(reviewed, str):
        errors.append("verified_on must be YYYY-MM-DD")
    else:
        try:
            date = dt.date.fromisoformat(reviewed)
            age = (dt.date.today() - date).days
            if age < 0 or age > 180:
                errors.append("verified_on must not be future-dated or older than 180 days")
        except ValueError:
            errors.append("verified_on must be YYYY-MM-DD")
    report = data.get("compatibility_report")
    if not isinstance(report, str) or not report.strip():
        errors.append("compatibility_report must identify a device-derived comparison report")
    elif re.search(r"synthetic|fixture|placeholder|example", report, re.I):
        errors.append("compatibility_report cannot point to synthetic or placeholder evidence")
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--vendor-dir", type=Path, required=True)
    parser.add_argument("--provenance", type=Path)
    parser.add_argument("--proprietary-files", type=Path)
    parser.add_argument("--release", action="store_true")
    args = parser.parse_args()
    errors = []
    if args.proprietary_files:
        errors.extend(validate_manifest_header(args.proprietary_files))
    git = subprocess.run(
        ["git", "-C", str(args.vendor_dir), "rev-parse", "HEAD"],
        text=True, capture_output=True, check=False,
    )
    if git.returncode:
        errors.append(f"vendor directory is not a readable Git checkout: {git.stderr.strip()}")
    else:
        actual = git.stdout.strip()
        print(f"vendor HEAD: {actual}")
        if actual != EXPECTED_VENDOR_COMMIT:
            errors.append(f"vendor checkout must be pinned to {EXPECTED_VENDOR_COMMIT}")
    for relative in ("Android.bp", "BoardConfigVendor.mk", "op6893-vendor.mk", "proprietary"):
        if not (args.vendor_dir / relative).exists():
            errors.append(f"vendor checkout is missing {relative}")
    if args.provenance:
        try:
            errors.extend(validate_provenance(load_json(args.provenance)))
        except ValueError as error:
            errors.append(str(error))
    else:
        errors.append("DN2101 A.20 extraction provenance file is missing")
    for error in errors:
        print("[BLOCKER] " + error)
    if errors:
        print(f"[NOT VERIFIED] vendor source/provenance has {len(errors)} blocker(s)")
        return 1 if args.release else 0
    print("[PASS] pinned vendor tree and DN2101 A.20 extraction provenance validated")
    return 0


if __name__ == "__main__":
    sys.exit(main())

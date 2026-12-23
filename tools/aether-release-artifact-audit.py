#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Validate AETHER target-files, build-log and physical-device release evidence."""

import argparse
import hashlib
import json
import re
import sys
import zipfile
from pathlib import Path

REQUIRED_IMAGES = (
    "boot.img", "recovery.img", "dtbo.img",
    "vbmeta.img", "vbmeta_system.img", "vbmeta_vendor.img",
    "system.img", "vendor.img", "product.img", "system_ext.img", "odm.img",
)
REQUIRED_TARGET_FILES = (
    "META/misc_info.txt",
    "META/apkcerts.txt",
    "META/otakeys.txt",
    "PRODUCT/app/AetherLauncher/AetherLauncher.apk",
)
REQUIRED_DEVICE_TESTS = (
    "boot", "recovery", "ril", "wifi", "bluetooth", "camera",
    "nfc", "gps", "fingerprint", "audio", "microphone", "speaker",
    "charging", "vibration", "sensors", "display", "touchscreen", "rotation",
    "notifications", "calls", "sms", "usb_otg", "storage",
    "aod", "thermal", "suspend", "encryption", "selinux", "avb", "ota",
)
GMS_MARKERS = (
    "GmsCore.apk", "PrebuiltGmsCore.apk", "GoogleServicesFramework.apk", "Phonesky.apk",
    "GooglePartnerSetup.apk", "GoogleOneTimeInitializer.apk",
)


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def parse_properties(text):
    values = {}
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip()
    return values


def read_target_files(path, blockers):
    try:
        archive = zipfile.ZipFile(path)
    except (OSError, zipfile.BadZipFile) as error:
        blockers.append(f"target-files package is not a readable ZIP: {error}")
        return None, None, None

    with archive:
        names = archive.namelist()
        name_set = set(names)
        if len(names) != len(name_set):
            blockers.append("target-files ZIP contains duplicate entry names")
        bad_member = archive.testzip()
        if bad_member:
            blockers.append(f"target-files ZIP CRC validation failed at {bad_member}")

        for member in REQUIRED_TARGET_FILES:
            if member not in name_set:
                blockers.append(f"target-files package is missing {member}")
        for image in REQUIRED_IMAGES:
            member = "IMAGES/" + image
            if member not in name_set:
                blockers.append(f"target-files package is missing {member}")
        for member in REQUIRED_TARGET_FILES + tuple("IMAGES/" + image for image in REQUIRED_IMAGES):
            if member in name_set and archive.getinfo(member).file_size <= 0:
                blockers.append(f"target-files package contains an empty required artifact: {member}")

        for name in names:
            if any(marker.lower() in name.lower() for marker in GMS_MARKERS):
                blockers.append(f"target-files package contains disallowed GMS payload: {name}")

        properties = {}
        property_members = [
            name for name in names
            if name.endswith("/build.prop") or name == "build.prop"
        ]
        if not any(name.startswith("PRODUCT/") for name in property_members):
            blockers.append("target-files package is missing PRODUCT build properties")
        for props_member in property_members:
            properties.update(parse_properties(archive.read(props_member).decode("utf-8", "replace")))

        misc = {}
        if "META/misc_info.txt" in name_set:
            for line in archive.read("META/misc_info.txt").decode("utf-8", "replace").splitlines():
                if "=" in line and not line.lstrip().startswith("#"):
                    key, value = line.split("=", 1)
                    misc[key.strip()] = value.strip()

        apkcerts = ""
        if "META/apkcerts.txt" in name_set:
            apkcerts = archive.read("META/apkcerts.txt").decode("utf-8", "replace")

    return properties, misc, apkcerts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target-files", type=Path, required=True)
    parser.add_argument("--build-log", type=Path, required=True)
    parser.add_argument("--device-validation-report", type=Path, required=True)
    parser.add_argument("--release", action="store_true")
    args = parser.parse_args()

    blockers = []
    for label, path in (
        ("target-files package", args.target_files),
        ("full Android build log", args.build_log),
        ("physical-device validation report", args.device_validation_report),
    ):
        if not path.is_file() or path.stat().st_size == 0:
            blockers.append(f"{label} is missing or empty: {path}")

    if blockers:
        for blocker in blockers:
            print("[BLOCKER] " + blocker)
        return 2

    target_hash = sha256(args.target_files)
    build_hash = sha256(args.build_log)
    build_completed = False
    product_target_seen = False
    try:
        with args.build_log.open("r", encoding="utf-8", errors="replace") as stream:
            for line in stream:
                lower = line.lower()
                build_completed = build_completed or "build completed successfully" in lower
                product_target_seen = product_target_seen or "aether_op6893" in lower
    except OSError as error:
        blockers.append(f"could not read full Android build log: {error}")
    if not build_completed:
        blockers.append("full Android build log does not contain the successful build completion marker")
    if not product_target_seen:
        blockers.append("full Android build log does not identify the aether_op6893 product target")
    try:
        properties, misc, apkcerts = read_target_files(args.target_files, blockers)
    except (OSError, zipfile.BadZipFile, RuntimeError, KeyError) as error:
        blockers.append(f"could not inspect target-files ZIP contents: {error}")
        properties, misc, apkcerts = None, None, ""
    if apkcerts is None:
        apkcerts = ""

    if properties is not None:
        if properties.get("ro.aether.version") != "27.3.1":
            blockers.append("target-files PRODUCT build properties do not identify AETHER 27.3.1")
        if properties.get("ro.aether.codename") != "denniz":
            blockers.append("target-files PRODUCT build properties do not identify device codename denniz")
        if properties.get("ro.build.version.release", "").split(".", 1)[0] != "16":
            blockers.append("target-files build properties do not identify Android 16")
        if properties.get("ro.build.version.sdk") != "36":
            blockers.append("target-files build properties do not identify Android API level 36")
        if properties.get("ro.product.model") != "OnePlus Nord 2 5G":
            blockers.append("target-files build properties do not identify OnePlus Nord 2 5G")
        if properties.get("ro.product.brand") != "OnePlus":
            blockers.append("target-files build properties do not identify OnePlus brand")
        if properties.get("ro.product.manufacturer") != "OnePlus":
            blockers.append("target-files build properties do not identify OnePlus manufacturer")
        fingerprint = properties.get("ro.build.fingerprint", "")
        if not fingerprint:
            blockers.append("target-files PRODUCT build properties are missing ro.build.fingerprint")
    else:
        fingerprint = ""

    if misc is not None:
        if misc.get("ab_update", "").lower() not in ("false", "0"):
            blockers.append("target-files misc_info must explicitly declare ab_update=false")
        if misc.get("avb_enable", "").lower() not in ("true", "1"):
            blockers.append("target-files misc_info must explicitly declare avb_enable=true")
        if misc.get("use_dynamic_partitions", "").lower() not in ("true", "1"):
            blockers.append("target-files misc_info must explicitly declare use_dynamic_partitions=true")
        dynamic_partitions = set(misc.get("dynamic_partition_list", "").split())
        required_dynamic = {"system", "vendor", "product", "system_ext", "odm"}
        if not required_dynamic.issubset(dynamic_partitions):
            blockers.append("target-files dynamic_partition_list is missing: "
                            + ", ".join(sorted(required_dynamic - dynamic_partitions)))

    launcher_cert_line = next(
        (line for line in apkcerts.splitlines() if 'name="AetherLauncher.apk"' in line), ""
    )
    if not launcher_cert_line:
        blockers.append("target-files APK certificate inventory does not include AetherLauncher.apk")
    elif 'certificate="platform"' not in launcher_cert_line:
        blockers.append("AetherLauncher.apk is not recorded with the platform signing certificate")
    else:
        key_match = re.search(r'private_key="([^"]+)"', launcher_cert_line)
        if not key_match:
            blockers.append("AetherLauncher.apk platform certificate entry is missing its private_key provenance")
        else:
            key_path = key_match.group(1).lower()
            if ("build/make/target/product/security" in key_path
                    or "build/target/product/security" in key_path
                    or "testkey" in key_path):
                blockers.append("AetherLauncher.apk is configured with an AOSP test platform signing key")

    try:
        report = json.loads(args.device_validation_report.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        blockers.append(f"physical-device validation report is not valid JSON: {error}")
        report = {}

    if not isinstance(report, dict):
        blockers.append("physical-device validation report must be a top-level JSON object")
        report = {}

    if report.get("schema_version") != 1:
        blockers.append("device validation report schema_version must be 1")
    if report.get("device_codename") != "denniz":
        blockers.append("device validation report must identify denniz")
    if report.get("tested_on_device") is not True:
        blockers.append("device validation report must confirm physical-device testing")
    if report.get("build_fingerprint") != fingerprint:
        blockers.append("device validation build fingerprint does not match target-files")
    if report.get("target_files_sha256") != target_hash:
        blockers.append("device validation target_files_sha256 does not match the supplied target-files ZIP")
    if report.get("build_log_sha256") != build_hash:
        blockers.append("device validation build_log_sha256 does not match the supplied full build log")
    serial_hash = report.get("device_serial_sha256", "")
    if not re.fullmatch(r"[0-9a-f]{64}", serial_hash) or serial_hash == "0" * 64:
        blockers.append("device validation report must contain a non-placeholder SHA-256 hash of the tested device serial")
    tests = report.get("tests")
    if not isinstance(tests, dict):
        blockers.append("device validation report must contain a tests object")
    else:
        for test in REQUIRED_DEVICE_TESTS:
            if tests.get(test) != "passed":
                blockers.append(f"physical-device validation is missing a passed result for {test}")

    print("AETHER release build/device evidence audit")
    print(f"  target-files SHA-256: {target_hash}")
    print(f"  build log SHA-256: {build_hash}")
    print(f"  build fingerprint: {fingerprint or '<missing>'}")
    print(f"  required device tests: {len(REQUIRED_DEVICE_TESTS)}")
    for blocker in blockers:
        print("[BLOCKER] " + blocker)

    if blockers:
        print(f"Release evidence audit failed: {len(blockers)} blocker(s)")
        return 2
    print("[PASS] Target-files, full build log and physical-device report are hash-bound and complete.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Regression tests for the AETHER build/device release evidence audit."""

import hashlib
import json
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
AUDIT = ROOT / "tools" / "aether-release-artifact-audit.py"
IMAGES = (
    "boot.img", "recovery.img", "dtbo.img",
    "vbmeta.img", "vbmeta_system.img", "vbmeta_vendor.img",
    "system.img", "vendor.img", "product.img", "system_ext.img", "odm.img",
)
TESTS = (
    "boot", "recovery", "ril", "wifi", "bluetooth", "camera",
    "nfc", "gps", "fingerprint", "audio", "microphone", "speaker",
    "charging", "vibration", "sensors", "display", "touchscreen", "rotation",
    "notifications", "calls", "sms", "usb_otg", "storage",
    "aod", "thermal", "suspend", "encryption", "selinux", "avb", "ota",
)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rewrite_member(path, member, content):
    replacement = path.with_suffix(".rewrite.zip")
    with zipfile.ZipFile(path, "r") as source, zipfile.ZipFile(
            replacement, "w", compression=zipfile.ZIP_DEFLATED) as output:
        for info in source.infolist():
            data = content.encode("utf-8") if info.filename == member else source.read(info.filename)
            output.writestr(info.filename, data)
    replacement.replace(path)


def invoke(target, build_log, report):
    return subprocess.run(
        [sys.executable, str(AUDIT), "--target-files", str(target),
         "--build-log", str(build_log), "--device-validation-report", str(report),
         "--release"],
        capture_output=True, text=True, check=False,
    )


def fixture(root):
    target = root / "target_files.zip"
    build_log = root / "build.log"
    report = root / "device-validation.json"
    fingerprint = "OnePlus/denniz/denniz:16/AETHER_27.3.1/eng.aether.20261223:userdebug/test-keys"
    with zipfile.ZipFile(target, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("META/misc_info.txt",
            "ab_update=false\navb_enable=true\nuse_dynamic_partitions=true\n"
            "dynamic_partition_list=system vendor product system_ext odm\n")
        archive.writestr("META/apkcerts.txt",
            'name="AetherLauncher.apk" certificate="platform" private_key="keys/aether/platform.pk8"\n')
        archive.writestr("META/otakeys.txt", "synthetic OTA public key fixture\n")
        archive.writestr("PRODUCT/build.prop",
            "ro.aether.version=27.3.1\nro.aether.codename=denniz\nro.product.model=OnePlus Nord 2 5G\nro.product.brand=OnePlus\nro.product.manufacturer=OnePlus\n")
        archive.writestr("SYSTEM/build.prop", "ro.build.version.release=16\nro.build.version.sdk=36\nro.build.fingerprint=" + fingerprint + "\n")
        archive.writestr("PRODUCT/app/AetherLauncher/AetherLauncher.apk", b"synthetic APK fixture")
        for image in IMAGES:
            archive.writestr("IMAGES/" + image, ("synthetic " + image).encode())
    build_log.write_text(
        "Build target: aether_op6893-userdebug\n#### build completed successfully (00:01 (mm:ss)) ####\n",
        encoding="utf-8",
    )
    report_data = {
        "schema_version": 1,
        "device_codename": "denniz",
        "tested_on_device": True,
        "build_fingerprint": fingerprint,
        "target_files_sha256": digest(target),
        "build_log_sha256": digest(build_log),
        "device_serial_sha256": "a" * 64,
        "tests": {name: "passed" for name in TESTS},
    }
    report.write_text(json.dumps(report_data, indent=2), encoding="utf-8")
    return target, build_log, report, report_data


def main():
    with tempfile.TemporaryDirectory(prefix="aether-release-evidence-") as temp:
        root = Path(temp)
        target, build_log, report, report_data = fixture(root)

        result = invoke(target, build_log, report)
        if result.returncode != 0:
            print(result.stdout)
            print(result.stderr, file=sys.stderr)
            raise SystemExit("valid synthetic release evidence was rejected")

        # A report cannot be reused with a different target-files package.
        with zipfile.ZipFile(target, "a") as archive:
            archive.writestr("IMAGES/extra-unreviewed.img", b"tamper")
        result = invoke(target, build_log, report)
        if result.returncode == 0 or "target_files_sha256 does not match" not in result.stdout:
            raise SystemExit("target-files hash mismatch was not rejected")

        # The launcher must not inherit the AOSP test platform signing key.
        target, build_log, report, report_data = fixture(root)
        rewrite_member(
            target, "META/apkcerts.txt",
            'name="AetherLauncher.apk" certificate="platform" private_key="build/make/target/product/security/platform.pk8"\\n',
        )
        report_data["target_files_sha256"] = digest(target)
        report.write_text(json.dumps(report_data, indent=2), encoding="utf-8")
        result = invoke(target, build_log, report)
        if result.returncode == 0 or "AOSP test platform signing key" not in result.stdout:
            raise SystemExit("AetherLauncher AOSP test signing key was not rejected")

        # GMS payloads are forbidden even if the evidence hashes are updated.
        target, build_log, report, report_data = fixture(root)
        with zipfile.ZipFile(target, "a") as archive:
            archive.writestr("PRODUCT/app/PrebuiltGmsCore/PrebuiltGmsCore.apk", b"synthetic GMS fixture")
        report_data["target_files_sha256"] = digest(target)
        report.write_text(json.dumps(report_data, indent=2), encoding="utf-8")
        result = invoke(target, build_log, report)
        if result.returncode == 0 or "disallowed GMS payload" not in result.stdout:
            raise SystemExit("GMS payload in target-files was not rejected")

        # Restore a fresh valid target-files package and test an incomplete device matrix.
        target, build_log, report, report_data = fixture(root)
        report_data["tests"]["camera"] = "failed"
        report.write_text(json.dumps(report_data, indent=2), encoding="utf-8")
        result = invoke(target, build_log, report)
        if result.returncode == 0 or "camera" not in result.stdout:
            raise SystemExit("failed camera validation was not rejected")

        # An empty JSON object is not a valid physical-device report.
        target, build_log, report, report_data = fixture(root)
        report.write_text("{}", encoding="utf-8")
        result = invoke(target, build_log, report)
        if result.returncode == 0 or "schema_version must be 1" not in result.stdout:
            raise SystemExit("empty physical-device validation report was not rejected")

        # Build completion must be explicit, not inferred from the presence of a ZIP.
        target, build_log, report, report_data = fixture(root)
        build_log.write_text("build started; no completion marker\n", encoding="utf-8")
        report_data["build_log_sha256"] = digest(build_log)
        report.write_text(json.dumps(report_data, indent=2), encoding="utf-8")
        result = invoke(target, build_log, report)
        if result.returncode == 0 or "successful build completion marker" not in result.stdout:
            raise SystemExit("incomplete Android build log was not rejected")

    print("AETHER release artifact audit tests passed.")


if __name__ == "__main__":
    main()

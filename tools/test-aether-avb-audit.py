#!/usr/bin/env python3
"""Regression tests for AVB signing algorithm validation."""
import importlib.util
import subprocess
import sys
import tempfile
from pathlib import Path

MODULE = Path(__file__).with_name("aether-avb-audit.py")
SPEC = importlib.util.spec_from_file_location("aether_avb_audit", MODULE)
AUDIT = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(AUDIT)


def main():
    valid = """BOARD_AVB_ENABLE := true
BOARD_AVB_KEY_PATH := keys/aether.pem
BOARD_AVB_ALGORITHM := SHA256_RSA4096
BOARD_AVB_ROLLBACK_INDEX := 0
BOARD_AVB_ROLLBACK_INDEX_LOCATION := 0
BOARD_AVB_RECOVERY_KEY_PATH := keys/recovery.pem
BOARD_AVB_RECOVERY_ALGORITHM := SHA256_RSA2048
BOARD_AVB_RECOVERY_ROLLBACK_INDEX := 0
BOARD_AVB_RECOVERY_ROLLBACK_INDEX_LOCATION := 1
BOARD_AVB_VBMETA_SYSTEM_KEY_PATH := keys/system.pem
BOARD_AVB_VBMETA_SYSTEM_ALGORITHM := SHA256_RSA4096
BOARD_AVB_VBMETA_SYSTEM_ROLLBACK_INDEX := 0
BOARD_AVB_VBMETA_SYSTEM_ROLLBACK_INDEX_LOCATION := 2
BOARD_AVB_VBMETA_VENDOR_KEY_PATH := keys/vendor.pem
BOARD_AVB_VBMETA_VENDOR_ALGORITHM := SHA256_RSA4096
BOARD_AVB_VBMETA_VENDOR_ROLLBACK_INDEX := 0
BOARD_AVB_VBMETA_VENDOR_ROLLBACK_INDEX_LOCATION := 3
"""
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "BoardConfig.mk"
        path.write_text(valid, encoding="utf-8")
        values = AUDIT.read_make_vars(path)
        assert values["BOARD_AVB_ALGORITHM"] == "SHA256_RSA4096"
        assert AUDIT.audit_values(values) == []

        assignments = """BOARD_AVB_ENABLE = false
BOARD_AVB_ENABLE := true
BOARD_AVB_MAKE_VBMETA_IMAGE_ARGS := --flags 3
BOARD_AVB_MAKE_VBMETA_IMAGE_ARGS ::= --flags 0
BOARD_AVB_MAKE_VBMETA_IMAGE_ARGS += --foo
BOARD_AVB_MAKE_VBMETA_IMAGE_ARGS ?= --flags 3
"""
        path.write_text(assignments, encoding="utf-8")
        values = AUDIT.read_make_vars(path)
        assert values["BOARD_AVB_ENABLE"] == "true", values
        assert values["BOARD_AVB_MAKE_VBMETA_IMAGE_ARGS"] == "--flags 0 --foo", values
        assert not any("disable hashtree and verification" in item
                       for item in AUDIT.audit_values(values))


        unsupported = valid.replace(
            "BOARD_AVB_ALGORITHM := SHA256_RSA4096",
            "BOARD_AVB_ALGORITHM := UNSUPPORTED"
        )
        path.write_text(unsupported, encoding="utf-8")
        blockers = AUDIT.audit_values(AUDIT.read_make_vars(path))
        assert any("BOARD_AVB_ALGORITHM" in item for item in blockers), blockers

        missing = valid.replace(
            "BOARD_AVB_ALGORITHM := SHA256_RSA4096", ""
        )
        path.write_text(missing, encoding="utf-8")
        blockers = AUDIT.audit_values(AUDIT.read_make_vars(path))
        assert any("BOARD_AVB_ALGORITHM" in item for item in blockers), blockers

        delegated_unsupported = valid.replace(
            "BOARD_AVB_VBMETA_VENDOR_ALGORITHM := SHA256_RSA4096",
            "BOARD_AVB_VBMETA_VENDOR_ALGORITHM := SHA1_RSA2048"
        )
        path.write_text(delegated_unsupported, encoding="utf-8")
        blockers = AUDIT.audit_values(AUDIT.read_make_vars(path))
        assert any("BOARD_AVB_VBMETA_VENDOR_ALGORITHM" in item for item in blockers), blockers

        delegated_missing = valid.replace(
            "BOARD_AVB_RECOVERY_ALGORITHM := SHA256_RSA2048", ""
        )
        path.write_text(delegated_missing, encoding="utf-8")
        blockers = AUDIT.audit_values(AUDIT.read_make_vars(path))
        assert any("BOARD_AVB_RECOVERY_ALGORITHM" in item for item in blockers), blockers

        duplicate_location = valid.replace(
            "BOARD_AVB_RECOVERY_ROLLBACK_INDEX_LOCATION := 1",
            "BOARD_AVB_RECOVERY_ROLLBACK_INDEX_LOCATION := 0"
        )
        path.write_text(duplicate_location, encoding="utf-8")
        blockers = AUDIT.audit_values(AUDIT.read_make_vars(path))
        assert any("rollback index location 0 is reused" in item for item in blockers), blockers

        disabled_verification = valid + "BOARD_AVB_MAKE_VBMETA_IMAGE_ARGS += --flags 3\n"
        path.write_text(disabled_verification, encoding="utf-8")
        blockers = AUDIT.audit_values(AUDIT.read_make_vars(path))
        assert any("disable hashtree and verification" in item for item in blockers), blockers

        equals_disabled_verification = valid + "BOARD_AVB_MAKE_VBMETA_IMAGE_ARGS += --flags=3\n"
        path.write_text(equals_disabled_verification, encoding="utf-8")
        blockers = AUDIT.audit_values(AUDIT.read_make_vars(path))
        assert any("disable hashtree and verification" in item for item in blockers), blockers

        non_disabling_flags = valid + "BOARD_AVB_MAKE_VBMETA_IMAGE_ARGS += --flags 2\n"
        path.write_text(non_disabling_flags, encoding="utf-8")
        blockers = AUDIT.audit_values(AUDIT.read_make_vars(path))
        assert not any("disable hashtree and verification" in item for item in blockers), blockers

        missing_enable = valid.replace("BOARD_AVB_ENABLE := true", "")
        path.write_text(missing_enable, encoding="utf-8")
        blockers = AUDIT.audit_values(AUDIT.read_make_vars(path))
        assert any("BOARD_AVB_ENABLE must be true" in item for item in blockers), blockers

        # Verify the command-line release gate is reflected in the process status.
        path.write_text("BOARD_AVB_ENABLE := false\n", encoding="utf-8")
        informational = subprocess.run(
            [sys.executable, str(MODULE), str(path)],
            capture_output=True, text=True, check=False
        )
        release = subprocess.run(
            [sys.executable, str(MODULE), str(path), "--release"],
            capture_output=True, text=True, check=False
        )
        assert informational.returncode == 0, informational.stdout + informational.stderr
        assert release.returncode == 1, release.stdout + release.stderr
        assert "[BLOCKER]" in release.stdout

        test_key = valid.replace(
            "BOARD_AVB_RECOVERY_KEY_PATH := keys/recovery.pem",
            "BOARD_AVB_RECOVERY_KEY_PATH := external/avb/test/data/testkey_rsa2048.pem"
        )
        path.write_text(test_key, encoding="utf-8")
        blockers = AUDIT.audit_values(AUDIT.read_make_vars(path))
        assert any("BOARD_AVB_RECOVERY_KEY_PATH uses an AOSP test key" in item
                   for item in blockers), blockers

        invalid_rollback = valid.replace(
            "BOARD_AVB_VBMETA_VENDOR_ROLLBACK_INDEX := 0",
            "BOARD_AVB_VBMETA_VENDOR_ROLLBACK_INDEX := $(SOME_INDEX)"
        )
        path.write_text(invalid_rollback, encoding="utf-8")
        blockers = AUDIT.audit_values(AUDIT.read_make_vars(path))
        assert any("BOARD_AVB_VBMETA_VENDOR_ROLLBACK_INDEX must be explicitly configured"
                   in item for item in blockers), blockers

    print("AVB policy enforcement regression tests passed.")


if __name__ == "__main__":
    main()

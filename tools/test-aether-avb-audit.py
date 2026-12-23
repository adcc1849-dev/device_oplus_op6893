#!/usr/bin/env python3
"""Regression tests for AVB signing algorithm validation."""
import importlib.util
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
        path.write_text(valid.replace(
            "BOARD_AVB_ALGORITHM := SHA256_RSA4096",
            "BOARD_AVB_ALGORITHM := UNSUPPORTED"
        ), encoding="utf-8")
        values = AUDIT.read_make_vars(path)
        assert values["BOARD_AVB_ALGORITHM"] == "UNSUPPORTED"
        path.write_text(valid.replace(
            "BOARD_AVB_ALGORITHM := SHA256_RSA4096", ""
        ), encoding="utf-8")
        values = AUDIT.read_make_vars(path)
        assert "BOARD_AVB_ALGORITHM" not in values

    print("AVB algorithm parser regression tests passed.")


if __name__ == "__main__":
    main()

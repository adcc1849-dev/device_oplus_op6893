#!/usr/bin/env python3
"""Regression tests for VINTF HIDL version and structural checks."""
import importlib.util
import tempfile
from pathlib import Path

MODULE = Path(__file__).with_name("aether-vintf-structure-audit.py")
SPEC = importlib.util.spec_from_file_location("aether_vintf_audit", MODULE)
AUDIT = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(AUDIT)


def main():
    assert AUDIT.hidl_version_is_declared("2.0", ["2.0-2"])
    assert AUDIT.hidl_version_is_declared("2.1", ["2.0-2"])
    assert AUDIT.hidl_version_is_declared("2.2", ["2.0-2"])
    assert not AUDIT.hidl_version_is_declared("2.3", ["2.0-2"])
    assert not AUDIT.hidl_version_is_declared("3.0", ["2.0-2"])
    assert AUDIT.hidl_version_is_declared("1.6", ["1.2", "1.6"])
    assert not AUDIT.hidl_version_is_declared("1.5", ["1.2", "1.6"])

    aidl_valid = """<manifest version="4.0" type="device" target-level="6">
      <hal format="aidl"><name>vendor.example.radio</name><version>1</version>
        <fqname>IRadioStable/OplusRadio0</fqname></hal>
    </manifest>"""
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "aidl.xml"
        path.write_text(aidl_valid, encoding="utf-8")
        assert AUDIT.audit(path, "device") == []
        malformed = aidl_valid.replace("IRadioStable/OplusRadio0", "@1.0::IRadioStable/OplusRadio0")
        path.write_text(malformed, encoding="utf-8")
        assert any("malformed AIDL fqname" in item for item in AUDIT.audit(path, "device"))
        malformed_instance = aidl_valid.replace("IRadioStable/OplusRadio0", "IRadioStable/slot/extra")
        path.write_text(malformed_instance, encoding="utf-8")
        assert any("malformed AIDL fqname" in item for item in AUDIT.audit(path, "device"))
        for invalid_name in (
            ".IRadioStable/OplusRadio0",
            "vendor..IRadioStable/OplusRadio0",
            "vendor.example./OplusRadio0",
            "IRadioStable/default..instance",
        ):
            malformed_name = aidl_valid.replace(
                "IRadioStable/OplusRadio0", invalid_name
            )
            path.write_text(malformed_name, encoding="utf-8")
            assert any(
                "malformed AIDL fqname" in item
                for item in AUDIT.audit(path, "device")
            ), invalid_name

    valid = """<manifest version="4.0" type="device" target-level="6">
      <hal format="hidl">
        <name>android.hardware.example</name>
        <transport>hwbinder</transport>
        <version>2.0-2</version>
        <interface><name>IExample</name><instance>default</instance></interface>
        <fqname>@2.2::IExample/default</fqname>
      </hal>
    </manifest>"""
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "manifest.xml"
        path.write_text(valid, encoding="utf-8")
        assert AUDIT.audit(path, "device") == []

        mismatch = valid.replace("@2.2::", "@2.3::")
        path.write_text(mismatch, encoding="utf-8")
        errors = AUDIT.audit(path, "device")
        assert any("outside the declared HAL version list" in item for item in errors), errors

        duplicate = valid.replace(
            "<instance>default</instance>",
            "<instance>default</instance><instance>default</instance>"
        )
        path.write_text(duplicate, encoding="utf-8")
        errors = AUDIT.audit(path, "device")
        assert any("duplicate instance" in item for item in errors), errors

        duplicate_version = valid.replace(
            "<version>2.0-2</version>",
            "<version>2.0-2</version><version>2.0-2</version>"
        )
        path.write_text(duplicate_version, encoding="utf-8")
        errors = AUDIT.audit(path, "device")
        assert any("duplicate HAL version" in item for item in errors), errors

        duplicate_interface = valid.replace(
            "<interface><name>IExample</name><instance>default</instance></interface>",
            "<interface><name>IExample</name><instance>default</instance></interface>"
            "<interface><name>IExample</name><instance>other</instance></interface>"
        )
        path.write_text(duplicate_interface, encoding="utf-8")
        errors = AUDIT.audit(path, "device")
        assert any("duplicate interface declaration" in item for item in errors), errors

    print("VINTF structure, HIDL version-range and AIDL fqname regression tests passed.")


if __name__ == "__main__":
    main()

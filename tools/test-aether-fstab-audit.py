#!/usr/bin/env python3
"""Regression tests for the AETHER fstab static auditor."""
import importlib.util
import tempfile
from pathlib import Path

MODULE = Path(__file__).with_name("aether-fstab-audit.py")
SPEC = importlib.util.spec_from_file_location("aether_fstab_audit", MODULE)
AUDIT = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(AUDIT)


def run(text):
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "fstab"
        path.write_text(text, encoding="utf-8")
        entries, errors = AUDIT.parse_fstab(path)
        return entries, AUDIT.audit(entries, errors)


def main():
    clean = """/dev/block/by-name/system /system ext4 ro wait,avb,logical,first_stage_mount
/dev/block/by-name/userdata /data f2fs noatime wait,check,formattable
"""
    entries, findings = run(clean)
    assert len(entries) == 2 and not findings, findings

    competing = """/dev/block/mapper/system /system ext4 ro wait,avb,logical
/dev/block/mapper/system /system erofs ro wait,avb,logical
"""
    _, findings = run(competing)
    assert any("competing source/filesystem" in item for item in findings), findings

    duplicate = """/dev/block/by-name/nvdata /mnt/vendor/nvdata ext4 noatime wait,check
/dev/block/by-name/nvdata /mnt/vendor/nvdata ext4 noatime wait,check
"""
    _, findings = run(duplicate)
    assert any("duplicate identical" in item for item in findings), findings

    malformed = """/dev/block/by-name/system /system ext4 ro wait,,avb
"""
    _, findings = run(malformed)
    assert any("empty fs_mgr flag" in item for item in findings), findings

    bad_columns = """/dev/block/by-name/system /system ext4 ro wait
"""
    _, findings = run(bad_columns)
    assert any("expected 6 fields" in item for item in findings), findings

    print("fstab static audit regression tests passed.")


if __name__ == "__main__":
    main()

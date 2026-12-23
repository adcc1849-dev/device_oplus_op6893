#!/usr/bin/env python3
"""Regression tests for strict Nord 2 partition inventory validation."""
import datetime
import hashlib
import importlib.util
import json
import tempfile
from pathlib import Path

MODULE = Path(__file__).with_name("aether-ota-partition-audit.py")
SPEC = importlib.util.spec_from_file_location("aether_ota_audit", MODULE)
AUDIT = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(AUDIT)


def inventory():
    direct = [
        "boot", "recovery", "dtbo", "vbmeta", "vbmeta_system",
        "vbmeta_vendor", "super", "userdata", "metadata", "misc",
    ]
    logical = ["system", "system_ext", "vendor", "product", "odm"]
    sizes = {name: 1024 for name in direct if name != "super"}
    return {
        "schema_version": 2,
        "device_codename": "denniz",
        "fastboot_product": "oplus6893",
        "bootloader_unlocked": "yes",
        "bootloader_secure": "yes",
        "fastboot_is_userspace": "no",
        "current_slot": "none",
        "slot_topology": "a-only",
        "release_ready": True,
        "direct_partitions": direct,
        "logical_partitions": logical,
        "super_block_devices": ["super"],
        "super_block_device_sizes_bytes": {"super": 8192},
        "logical_partition_group_sizes_bytes": {"main": 4096},
        "partition_sizes_bytes": sizes,
        "evidence_sha256": {
            "fastboot_getvar_all": "a" * 64,
            "lpdump": "b" * 64,
        },
        "captured_at_utc": datetime.datetime.now(
            datetime.timezone.utc
        ).isoformat(),
    }


def expect_invalid(data, expected):
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "inventory.json"
        path.write_text(json.dumps(data), encoding="utf-8")
        try:
            AUDIT.read_inventory(path)
        except ValueError as error:
            assert expected in str(error), str(error)
        else:
            raise AssertionError("invalid partition inventory was accepted")


def main():
    valid = inventory()
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "inventory.json"
        path.write_text(json.dumps(valid), encoding="utf-8")
        names, kind, parsed = AUDIT.read_inventory(path)
        assert kind == "json"
        assert parsed["release_ready"] is True
        assert "boot" in names and "system" in names

    invalid_size = inventory()
    invalid_size["partition_sizes_bytes"]["boot"] = True
    expect_invalid(invalid_size, "positive integer byte size for boot")

    invalid_super = inventory()
    invalid_super["super_block_device_sizes_bytes"]["super"] = True
    expect_invalid(invalid_super, "positive byte sizes for exactly the listed super block devices")

    invalid_group = inventory()
    invalid_group["logical_partition_group_sizes_bytes"]["main"] = True
    expect_invalid(invalid_group, "positive maximum size for the main logical partition group")

    duplicate_super = inventory()
    duplicate_super["super_block_devices"].append("super")
    expect_invalid(duplicate_super, "duplicate super block devices")

    unlisted_super = inventory()
    unlisted_super["super_block_devices"] = ["super", "super_backup"]
    unlisted_super["super_block_device_sizes_bytes"]["super_backup"] = 4096
    expect_invalid(unlisted_super, "must also be listed as direct partitions")

    extra_super_size = inventory()
    extra_super_size["super_block_device_sizes_bytes"]["super_backup"] = 4096
    expect_invalid(extra_super_size, "positive byte sizes for exactly the listed super block devices")

    invalid_timestamp = inventory()
    invalid_timestamp["captured_at_utc"] = "2026-12-24T12:00:00"
    expect_invalid(invalid_timestamp, "must include a timezone")

    duplicate_direct = inventory()
    duplicate_direct["direct_partitions"].append("boot")
    expect_invalid(duplicate_direct, "duplicate direct or logical partition names")

    overlap = inventory()
    overlap["logical_partitions"].append("boot")
    expect_invalid(overlap, "both direct and logical")

    orphan_size = inventory()
    orphan_size["partition_sizes_bytes"]["ghost"] = 1024
    expect_invalid(orphan_size, "sizes for partitions absent from direct_partitions")

    print("OTA partition inventory schema, topology and numeric-type tests passed.")


if __name__ == "__main__":
    main()

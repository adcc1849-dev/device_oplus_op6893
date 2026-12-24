#!/usr/bin/env python3
"""Regression tests for the A.20 vendor provenance gate."""
import importlib.util
import tempfile
from pathlib import Path

PATH = Path(__file__).with_name("aether-vendor-provenance-audit.py")
SPEC = importlib.util.spec_from_file_location("vendor_audit", PATH)
AUDIT = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(AUDIT)


def valid():
    return {
        "schema_version": 1,
        "device_model": "DN2101",
        "project_id": "20827",
        "firmware_build": "DN2101_11_A.20",
        "vendor_repository": "Evolution-X-Devices/vendor_oplus_op6893",
        "vendor_commit": "bd964ff80aa2f3848276d44b9e87ac63ed3c66ce",
        "extraction_verified": True,
        "stock_ota_sha256": "a" * 64,
        "extraction_manifest_sha256": "b" * 64,
        "blob_inventory_sha256": "c" * 64,
        "extracted_from_firmware": "DN2101_11_A.20",
        "verified_on": "2026-12-24",
        "compatibility_report": "reports/dn2101-a20-vendor-compare.md",
    }


def main():
    assert AUDIT.validate_provenance(valid()) == []
    with tempfile.TemporaryDirectory() as directory:
        manifest = Path(directory) / "proprietary-files.txt"
        manifest.write_text("# Unpinned common blobs from DN2101_11_A.20\n", encoding="utf-8")
        assert AUDIT.validate_manifest_header(manifest) == []
        manifest.write_text("# Unpinned common blobs from DN2101_11_A.01_250711\n", encoding="utf-8")
        assert any("A.01" in error for error in AUDIT.validate_manifest_header(manifest))
    wrong_device = valid()
    wrong_device["device_model"] = "RMX3031"
    assert any("device_model" in error for error in AUDIT.validate_provenance(wrong_device))
    wrong_build = valid()
    wrong_build["extracted_from_firmware"] = "DN2101_11_F.59"
    assert any("extracted_from_firmware" in error for error in AUDIT.validate_provenance(wrong_build))
    missing_hash = valid()
    missing_hash["stock_ota_sha256"] = "unknown"
    assert any("stock_ota_sha256" in error for error in AUDIT.validate_provenance(missing_hash))
    synthetic = valid()
    synthetic["compatibility_report"] = "reports/synthetic-fixture.md"
    assert any("synthetic" in error for error in AUDIT.validate_provenance(synthetic))
    print("A.20 vendor provenance regression tests passed.")


if __name__ == "__main__":
    main()

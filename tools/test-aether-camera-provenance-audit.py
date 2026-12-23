#!/usr/bin/env python3
"""Regression tests for camera compatibility evidence freshness and provenance."""
import datetime
import hashlib
import importlib.util
import json
import tempfile
from pathlib import Path

MODULE = Path(__file__).with_name("aether-camera-provenance-audit.py")
SPEC = importlib.util.spec_from_file_location("aether_camera_audit", MODULE)
AUDIT = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(AUDIT)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        config = root / "CameraHWConfiguration.config"
        manifest = root / "proprietary-files.txt"
        runtime = root / "runtime.json"
        evidence_path = root / "evidence.json"
        config.write_text("Project = 20827\nsensorIdx[0] = 0x01; IMX766;\n", encoding="utf-8")
        manifest_text = (
            "odm/lib64/imx766_mipi_raw_tuning.so\n"
            "odm/lib64/libCamera_imx766mipiRaw20827_mode.so\n"
        )
        manifest.write_text(manifest_text, encoding="utf-8")
        today = datetime.date.today().isoformat()
        tests = {name: "passed" for name in AUDIT.RUNTIME_TESTS}
        shared = {
            "device_codename": "denniz",
            "tested_build_fingerprint": "OnePlus/denniz/aether:16/ABC/eng.test:userdebug/test-keys",
            "physical_sensor_ids": {"imx766": "IMX766-physical-module"},
            "runtime_tests": tests,
            "reviewed_on": today,
            "cross_project_compatibility_confirmed": False,
            "compatibility_reference": None,
        }
        report = dict(shared, schema_version=1, tested_on_device=True)
        runtime.write_text(json.dumps(report), encoding="utf-8")
        evidence = dict(
            shared,
            schema_version=1,
            runtime_test_report_sha256=sha(runtime),
            device_project_id="20827",
            camera_config_sha256=sha(config),
            proprietary_files_sha256=sha(manifest),
            active_sensor_ids=["imx766"],
            mode_library_project_ids={"imx766": ["20827"]},
            tested_on_device=True,
        )
        evidence_path.write_text(json.dumps(evidence), encoding="utf-8")
        args = (evidence_path, runtime, config, manifest, "20827",
                {"imx766"}, {"imx766": {"20827"}})
        errors = AUDIT.validate_compatibility_evidence(*args)
        assert not errors, errors

        boundary_date = (
            datetime.date.today() - datetime.timedelta(days=180)
        ).isoformat()
        boundary_evidence = dict(evidence, reviewed_on=boundary_date)
        boundary_report = dict(report, reviewed_on=boundary_date)
        runtime.write_text(json.dumps(boundary_report), encoding="utf-8")
        boundary_evidence["runtime_test_report_sha256"] = sha(runtime)
        evidence_path.write_text(json.dumps(boundary_evidence), encoding="utf-8")
        errors = AUDIT.validate_compatibility_evidence(*args)
        assert not errors, errors

        compact_date = datetime.date.today().strftime("%Y%m%d")
        compact_evidence = dict(evidence, reviewed_on=compact_date)
        compact_report = dict(report, reviewed_on=compact_date)
        runtime.write_text(json.dumps(compact_report), encoding="utf-8")
        compact_evidence["runtime_test_report_sha256"] = sha(runtime)
        evidence_path.write_text(json.dumps(compact_evidence), encoding="utf-8")
        errors = AUDIT.validate_compatibility_evidence(*args)
        assert any("must use YYYY-MM-DD format" in error for error in errors), errors

        stale = dict(evidence, reviewed_on=(
            datetime.date.today() - datetime.timedelta(days=181)
        ).isoformat())
        stale_report = dict(report, reviewed_on=stale["reviewed_on"])
        runtime.write_text(json.dumps(stale_report), encoding="utf-8")
        stale["runtime_test_report_sha256"] = sha(runtime)
        evidence_path.write_text(json.dumps(stale), encoding="utf-8")
        errors = AUDIT.validate_compatibility_evidence(*args)
        assert any("older than 180 days" in error for error in errors), errors

        cross_project = dict(evidence, reviewed_on=today,
                             mode_library_project_ids={"imx766": ["20615"]},
                             cross_project_compatibility_confirmed=True,
                             compatibility_reference="http://invalid.example")
        cross_report = dict(shared, schema_version=1, reviewed_on=today,
                             cross_project_compatibility_confirmed=True,
                             compatibility_reference="http://invalid.example")
        runtime.write_text(json.dumps(cross_report), encoding="utf-8")
        cross_project["runtime_test_report_sha256"] = sha(runtime)
        evidence_path.write_text(json.dumps(cross_project), encoding="utf-8")
        errors = AUDIT.validate_compatibility_evidence(
            evidence_path, runtime, config, manifest, "20827",
            {"imx766"}, {"imx766": {"20615"}}
        )
        assert any("must be an HTTPS source" in error for error in errors), errors

    print("Camera evidence provenance, freshness and HTTPS-reference tests passed.")


if __name__ == "__main__":
    main()

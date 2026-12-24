#!/usr/bin/env python3
"""Regression tests for the MT6893 CVE inventory validator."""
import datetime
import importlib.util
import json
import tempfile
from pathlib import Path

MODULE = Path(__file__).with_name("aether-kernel-firmware-audit.py")
SPEC = importlib.util.spec_from_file_location("aether_kernel_audit", MODULE)
AUDIT = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(AUDIT)

COMMIT = "a" * 40
BASE_ENTRY = {
    "cve_id": "CVE-2025-12345",
    "component": "kernel",
    "status": "not_affected",
    "assessment": "Reviewed the affected code path and confirmed this configuration does not include it.",
    "reference": "https://example.com/security/advisory",
}


def check(data, expected_errors):
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "cves.json"
        path.write_text(json.dumps(data), encoding="utf-8")
        errors = AUDIT.validate_cve_inventory(path, COMMIT)
        for expected in expected_errors:
            assert any(expected in error for error in errors), (expected, errors)
        if not expected_errors:
            assert not errors, errors


def test_schema_contract():
    schema_path = MODULE.parent.parent / "configs/security/kernel-cve-inventory.schema.json"
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    assert schema["properties"]["schema_version"]["const"] == 1
    assert schema["properties"]["entries"]["minItems"] == 1
    entry = schema["properties"]["entries"]["items"]
    assert set(entry["properties"]["component"]["enum"]) == {"kernel", "vendor_module", "firmware"}
    assert set(entry["properties"]["status"]["enum"]) == {
        "fixed", "not_affected", "affected", "under_investigation"
    }
    assert "fix_commit" in entry["allOf"][0]["then"]["required"]


def main():
    test_schema_contract()

    assert AUDIT.re.search(
        r"(?m)^\\s*BOARD_KERNEL_CMDLINE\\s*:?=.*(?:^|[\\s,])enforcing=1(?:[\\s,]|$)",
        "BOARD_KERNEL_CMDLINE := bootopt=64S3,32N2,64N2 enforcing=1",
    ), "explicit SELinux enforcing kernel argument was not recognized"
    assert not AUDIT.re.search(
        r"(?m)^\\s*BOARD_KERNEL_CMDLINE\\s*:?=.*(?:^|[\\s,])enforcing=1(?:[\\s,]|$)",
        "BOARD_KERNEL_CMDLINE := bootopt=64S3,32N2,64N2",
    ), "missing SELinux enforcing kernel argument was accepted"

    today = datetime.date.today()
    assert AUDIT.validate_review_date(today.isoformat()) == []
    assert AUDIT.validate_review_date(
        (today + datetime.timedelta(days=1)).isoformat()
    ), "future-dated evidence review was accepted"
    assert AUDIT.validate_review_date(
        (today - datetime.timedelta(days=180)).isoformat()
    ) == [], "180-day review boundary should remain valid"
    assert AUDIT.validate_review_date(
        (today - datetime.timedelta(days=181)).isoformat()
    ), "stale evidence review was accepted"
    assert AUDIT.validate_review_date("not-a-date"), "malformed evidence review was accepted"
    assert AUDIT.validate_review_date(today.strftime("%Y%m%d")), "non-canonical compact date was accepted"
    assert AUDIT.validate_review_date(None), "missing evidence review was accepted"

    base = {
        "schema_version": 1,
        "kernel_commit": COMMIT,
        "reviewed_on": datetime.date.today().isoformat(),
        "entries": [BASE_ENTRY],
    }
    check(base, [])

    duplicate = dict(base, entries=[BASE_ENTRY, dict(BASE_ENTRY)])
    check(duplicate, ["duplicate CVE-2025-12345"])

    affected = dict(base, entries=[dict(BASE_ENTRY, status="affected")])
    check(affected, ["remains affected"])

    investigating = dict(base, entries=[dict(BASE_ENTRY, status="under_investigation")])
    check(investigating, ["remains under_investigation"])

    missing_assessment = dict(base, entries=[dict(BASE_ENTRY, assessment="not sure")])
    check(missing_assessment, ["substantive assessment"])

    stale = dict(base, reviewed_on=(datetime.date.today() - datetime.timedelta(days=181)).isoformat())
    check(stale, ["older than 180 days"])

    wrong_revision = dict(base, kernel_commit="b" * 40)
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "cves.json"
        path.write_text(json.dumps(wrong_revision), encoding="utf-8")
        errors = AUDIT.validate_cve_inventory(path, COMMIT)
        assert any("does not match the pinned kernel source revision" in error for error in errors), errors

    print("CVE inventory schema, freshness, duplicate, disposition, assessment and revision tests passed.")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Audit MT6893 kernel hardening and firmware-security evidence."""
import argparse
import datetime
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

REQUIRED = {
    "CONFIG_RANDOMIZE_BASE": "y",
    "CONFIG_PANIC_ON_OOPS": "y",
    "CONFIG_SECURITY": "y",
    "CONFIG_SECURITY_SELINUX": "y",
    "CONFIG_ZRAM": "y",
}
EVIDENCE_FIELDS = (
    "kernel_commit",
    "kernel_config_sha256",
    "kernel_version",
    "cve_review_date",
    "cve_inventory_sha256",
    "vendor_module_manifest_sha256",
    "firmware_build",
    "firmware_variant",
    "firmware_manifest_sha256",
    "vintf_validation",
    "selinux_enforcing",
    "selinux_policy_sha256",
    "vintf_report_sha256",
)


def parse_config(path):
    values = {}
    for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw.strip()
        if line.startswith("CONFIG_") and "=" in line:
            key, value = line.split("=", 1)
            values[key] = value
        elif line.startswith("# CONFIG_") and line.endswith(" is not set"):
            values[line[2:].split(" is not set", 1)[0]] = "n"
    return values



def validate_review_date(value, label="cve_review_date"):
    """Reject malformed, future-dated, or stale security review timestamps."""
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        return [f"{label} must use YYYY-MM-DD format"]
    try:
        reviewed = datetime.date.fromisoformat(value)
    except ValueError:
        return [f"{label} must use YYYY-MM-DD format"]
    age = datetime.date.today() - reviewed
    if age.days < 0 or age.days > 180:
        return [f"{label} must be current (not future-dated or older than 180 days)"]
    return []

def validate_cve_inventory(path, expected_commit, kernel_source=None):
    """Validate CVE dispositions; a matching file hash alone is not an assessment."""
    errors = []
    try:
        inventory = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        return [f"CVE inventory cannot be read: {error}"]
    if not isinstance(inventory, dict) or inventory.get("schema_version") != 1:
        return ["CVE inventory schema_version must be 1"]
    commit = inventory.get("kernel_commit")
    if not isinstance(commit, str) or not re.fullmatch(r"[0-9a-f]{40}", commit):
        errors.append("CVE inventory kernel_commit must be a full lowercase 40-character Git SHA")
    elif expected_commit and commit != expected_commit.lower():
        errors.append("CVE inventory kernel_commit does not match the pinned kernel source revision")
    reviewed = inventory.get("reviewed_on")
    try:
        reviewed_date = datetime.date.fromisoformat(reviewed)
        age = datetime.date.today() - reviewed_date
        if age.days < 0 or age.days > 180:
            errors.append("CVE inventory review must be current (not future-dated or older than 180 days)")
    except (TypeError, ValueError):
        errors.append("CVE inventory reviewed_on must be an ISO date")
    entries = inventory.get("entries")
    if not isinstance(entries, list) or not entries:
        return errors + ["CVE inventory entries must be a non-empty array"]
    seen = set()
    allowed_status = {"fixed", "not_affected", "affected", "under_investigation"}
    for index, entry in enumerate(entries):
        prefix = f"CVE inventory entry {index}"
        if not isinstance(entry, dict):
            errors.append(f"{prefix} must be an object")
            continue
        cve = entry.get("cve_id")
        if not isinstance(cve, str) or not re.fullmatch(r"CVE-\d{4}-\d{4,}", cve):
            errors.append(f"{prefix} has an invalid cve_id")
        elif cve in seen:
            errors.append(f"CVE inventory contains duplicate {cve}")
        else:
            seen.add(cve)
        if entry.get("component") not in {"kernel", "vendor_module", "firmware"}:
            errors.append(f"{prefix} component must be kernel, vendor_module or firmware")
        status = entry.get("status")
        if status not in allowed_status:
            errors.append(f"{prefix} status is invalid")
        elif status in {"affected", "under_investigation"}:
            errors.append(f"{prefix} {cve or '<unknown>'} remains {status}")
        assessment = entry.get("assessment")
        if not isinstance(assessment, str) or len(assessment.strip()) < 20:
            errors.append(f"{prefix} requires a substantive assessment (at least 20 characters)")
        reference = entry.get("reference")
        if not isinstance(reference, str) or not re.match(r"^https://", reference):
            errors.append(f"{prefix} requires an HTTPS advisory or source reference")
        if status == "fixed":
            fix_commit = entry.get("fix_commit")
            if not isinstance(fix_commit, str) or not re.fullmatch(r"[0-9a-f]{40}", fix_commit):
                errors.append(f"{prefix} fixed disposition requires a full lowercase fix_commit")
            elif entry.get("component") == "kernel" and kernel_source is not None:
                try:
                    subprocess.run(
                        ["git", "-C", str(kernel_source), "merge-base", "--is-ancestor",
                         fix_commit, "HEAD"],
                        check=True, capture_output=True, text=True, timeout=15,
                    )
                except subprocess.CalledProcessError:
                    errors.append(f"{prefix} kernel fix_commit is not an ancestor of the pinned kernel HEAD")
                except (OSError, subprocess.TimeoutExpired) as error:
                    errors.append(f"{prefix} could not verify kernel fix_commit ancestry: {error}")
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--defconfig", type=Path, required=True)
    parser.add_argument("--kernel-config", type=Path)
    parser.add_argument("--kernel-makefile", type=Path, required=True)
    parser.add_argument("--board-config", type=Path, required=True)
    parser.add_argument("--security-evidence", type=Path)
    parser.add_argument("--cve-inventory", type=Path)
    parser.add_argument("--vendor-module-manifest", type=Path)
    parser.add_argument("--firmware-manifest", type=Path)
    parser.add_argument("--selinux-policy-manifest", type=Path)
    parser.add_argument("--vintf-report", type=Path)
    parser.add_argument("--kernel-source", type=Path)
    parser.add_argument("--expected-kernel-commit")
    parser.add_argument("--release", action="store_true")
    args = parser.parse_args()

    blockers = []
    reviews = []
    if not args.defconfig.is_file():
        blockers.append(f"kernel defconfig is missing: {args.defconfig}")
        config = {}
    else:
        config = parse_config(args.defconfig)

    if args.kernel_config is not None:
        if args.kernel_config.is_file():
            effective_config = parse_config(args.kernel_config)
        else:
            effective_config = {}
            blockers.append(f"generated kernel .config is missing: {args.kernel_config}")
    else:
        effective_config = config
        if args.release:
            blockers.append("release mode requires the generated kernel .config via --kernel-config")

    # Kconfig dependency chain: inspect the generated configuration when
    # available; the defconfig alone is not proof of the actual build result.
    if args.kernel_config is None and config.get("CONFIG_SECURITY_SELINUX_DEVELOP") == "y":
        effective_config.setdefault("CONFIG_SECURITY_SELINUX", "y")
        effective_config.setdefault("CONFIG_SECURITY", "y")
        reviews.append("SELinux parent symbols are implied by SELINUX_DEVELOP in defconfig; confirm generated .config and enforcing runtime state")
    for key, expected in REQUIRED.items():
        actual = effective_config.get(key, "<unset>")
        if actual != expected:
            blockers.append(f"effective kernel config: {key} must be {expected}; found {actual}")

    if effective_config.get("CONFIG_SECURITY_SELINUX_DEVELOP") == "y":
        reviews.append("CONFIG_SECURITY_SELINUX_DEVELOP=y; kernel defaults to permissive unless enforcing=1 is passed")

    if effective_config.get("CONFIG_ZRAM_WRITEBACK") == "y":
        reviews.append("CONFIG_ZRAM_WRITEBACK=y; verify fstab backing-store policy and runtime support")

    version = None
    if args.kernel_makefile.is_file():
        makefile = args.kernel_makefile.read_text(encoding="utf-8", errors="replace")
        fields = {}
        for name in ("VERSION", "PATCHLEVEL", "SUBLEVEL"):
            match = re.search(rf"(?m)^{name}\s*=\s*(\d+)", makefile)
            if match:
                fields[name] = match.group(1)
        if len(fields) == 3:
            version = ".".join(fields[name] for name in ("VERSION", "PATCHLEVEL", "SUBLEVEL"))
        else:
            reviews.append("kernel Makefile version fields are incomplete")
    else:
        blockers.append(f"kernel Makefile is missing: {args.kernel_makefile}")

    if not args.board_config.is_file():
        blockers.append(f"device BoardConfig is missing: {args.board_config}")
        board = ""
    else:
        board = args.board_config.read_text(encoding="utf-8", errors="replace")
    if effective_config.get("CONFIG_SECURITY_SELINUX_DEVELOP") == "y":
        if not re.search(
            r"(?m)^\\s*BOARD_KERNEL_CMDLINE\\s*:?=.*(?:^|[\\s,])enforcing=1(?:[\\s,]|$)",
            board,
        ):
            blockers.append(
                "CONFIG_SECURITY_SELINUX_DEVELOP=y requires enforcing=1 in BOARD_KERNEL_CMDLINE"
            )
        else:
            print("[PASS] SELinux development config is paired with enforcing=1 in BOARD_KERNEL_CMDLINE")
    if version and version.startswith("4.19."):
        reviews.append("Linux 4.19 upstream maintenance ended in December 2024; downstream CVE coverage must be proven")
    spl = re.search(r"(?m)^\s*VENDOR_SECURITY_PATCH\s*:?=\s*(\d{4}-\d{2}-\d{2})", board)
    spl_value = spl.group(1) if spl else "<unset>"

    print("AETHER MT6893 kernel and firmware audit")
    print(f"  kernel version: {version or '<unresolved>'}")
    print(f"  vendor security patch metadata: {spl_value}")
    print(f"  effective config: {args.kernel_config or '<defconfig only>'}")
    for key in REQUIRED:
        print(f"  {key}: {effective_config.get(key, '<unset>')}")
    for item in reviews:
        print("[REVIEW] " + item)

    actual_kernel_commit = None
    if args.expected_kernel_commit is not None:
        if not re.fullmatch(r"[0-9a-fA-F]{40}", args.expected_kernel_commit):
            blockers.append("--expected-kernel-commit must be a full 40-character Git SHA")
    elif args.release:
        blockers.append("release mode requires the pinned expected kernel revision from BoardConfig.mk")
    if args.kernel_source is not None:
        if not args.kernel_source.is_dir():
            if args.release:
                blockers.append("release mode requires the exact kernel source checkout via --kernel-source")
        else:
            try:
                actual_kernel_commit = subprocess.run(
                    ["git", "-C", str(args.kernel_source), "rev-parse", "HEAD"],
                    check=True, capture_output=True, text=True, timeout=15,
                ).stdout.strip()
                if args.expected_kernel_commit and actual_kernel_commit.lower() != args.expected_kernel_commit.lower():
                    blockers.append("checked-out kernel source HEAD does not match the pinned BoardConfig.mk revision")
                if args.release:
                    working_tree = subprocess.run(
                        ["git", "-C", str(args.kernel_source), "status", "--porcelain",
                         "--untracked-files=all"],
                        check=True, capture_output=True, text=True, timeout=15,
                    ).stdout
                    if working_tree.strip():
                        blockers.append("kernel source checkout is dirty; release evidence requires a clean, immutable source tree")
            except (OSError, subprocess.CalledProcessError, subprocess.TimeoutExpired) as error:
                blockers.append(f"could not verify kernel source Git HEAD: {error}")
    elif args.release:
        blockers.append("release mode requires the exact kernel source checkout via --kernel-source")

    if args.cve_inventory is not None:
        expected_cve_commit = actual_kernel_commit or args.expected_kernel_commit
        cve_errors = validate_cve_inventory(
            args.cve_inventory, expected_cve_commit, args.kernel_source
        )
        blockers.extend(cve_errors)
        if not cve_errors:
            print("[PASS] CVE inventory contains current, unique and dispositioned assessments; kernel fixes are ancestry-checked.")

    evidence = None
    if args.security_evidence and args.security_evidence.is_file():
        try:
            evidence = json.loads(args.security_evidence.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as error:
            blockers.append(f"security evidence JSON is invalid: {error}")
    if evidence is None:
        if args.release:
            blockers.append("machine-readable kernel/CVE/vendor-module/firmware evidence is missing")
        else:
            reviews.append("machine-readable kernel/CVE/vendor-module/firmware evidence is not supplied in source-only review mode")
    else:
        for field in EVIDENCE_FIELDS:
            value = evidence.get(field)
            if field in {"vintf_validation", "selinux_enforcing"}:
                valid = value is True
            else:
                valid = isinstance(value, str) and bool(value.strip())
            if not valid:
                blockers.append(f"security evidence field is missing or invalid: {field}")
        if args.kernel_config is not None and args.kernel_config.is_file():
            actual_config_hash = hashlib.sha256(args.kernel_config.read_bytes()).hexdigest()
            if evidence.get("kernel_config_sha256") != actual_config_hash:
                blockers.append("security evidence kernel_config_sha256 does not match the generated kernel .config")
        evidence_inputs = {
            "cve_inventory_sha256": args.cve_inventory,
            "vendor_module_manifest_sha256": args.vendor_module_manifest,
            "firmware_manifest_sha256": args.firmware_manifest,
            "selinux_policy_sha256": args.selinux_policy_manifest,
            "vintf_report_sha256": args.vintf_report,
        }
        for field, path in evidence_inputs.items():
            if path is None:
                if args.release:
                    blockers.append(f"release mode requires the source file for {field}")
                continue
            if not path.is_file():
                blockers.append(f"security evidence input file is missing: {path}")
                continue
            actual_hash = hashlib.sha256(path.read_bytes()).hexdigest()
            if evidence.get(field) != actual_hash:
                blockers.append(f"security evidence {field} does not match {path}")
        if isinstance(evidence.get("kernel_commit"), str) and not re.fullmatch(r"[0-9a-f]{40}", evidence["kernel_commit"]):
            blockers.append("security evidence kernel_commit must be a 40-character lowercase Git SHA-1")
        for field in ("cve_inventory_sha256", "firmware_manifest_sha256"):
            if isinstance(evidence.get(field), str) and not re.fullmatch(r"[0-9a-f]{64}", evidence[field]):
                blockers.append(f"{field} must be a 64-character lowercase SHA-256")
        if isinstance(evidence.get("vendor_module_manifest_sha256"), str) and not re.fullmatch(r"[0-9a-f]{64}", evidence["vendor_module_manifest_sha256"]):
            blockers.append("vendor_module_manifest_sha256 must be a 64-character lowercase SHA-256")
        if isinstance(evidence.get("selinux_policy_sha256"), str) and not re.fullmatch(r"[0-9a-f]{64}", evidence["selinux_policy_sha256"]):
            blockers.append("selinux_policy_sha256 must be a 64-character lowercase SHA-256")
        blockers.extend(validate_review_date(evidence.get("cve_review_date")))
        if args.cve_inventory is not None and args.cve_inventory.is_file():
            try:
                inventory_date = json.loads(
                    args.cve_inventory.read_text(encoding="utf-8")
                ).get("reviewed_on")
                if evidence.get("cve_review_date") != inventory_date:
                    blockers.append(
                        "security evidence cve_review_date does not match the CVE inventory reviewed_on date"
                    )
            except (OSError, json.JSONDecodeError, AttributeError):
                pass  # The inventory validator already reports the underlying defect.
        if version and evidence.get("kernel_version") != version:
            blockers.append("security evidence kernel_version does not match the kernel Makefile")
        if actual_kernel_commit and evidence.get("kernel_commit") != actual_kernel_commit:
            blockers.append("security evidence kernel_commit does not match the checked-out kernel source HEAD")

    for item in blockers:
        print("[BLOCKER] " + item)
    if args.release and (args.kernel_source is None or args.kernel_config is None
                         or not args.kernel_config.is_file() or args.expected_kernel_commit is None
                         or blockers or reviews):
        print(f"[BLOCKER] kernel/firmware release audit failed ({len(blockers)} blocker(s), {len(reviews)} review item(s))")
        return 1
    if blockers or reviews:
        print(f"[UNVERIFIED] {len(blockers)} blocker(s), {len(reviews)} review item(s); no kernel security claim is permitted")
    else:
        print("[PASS] Kernel hardening and firmware evidence fields are internally consistent.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

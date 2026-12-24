#!/usr/bin/env python3
"""Structural VINTF XML audit; does not replace checkvintf or runtime validation."""
import argparse
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

FQNAME = re.compile(r"@([0-9]+(?:\.[0-9]+)?)::([A-Za-z0-9_.]+)/([A-Za-z0-9_./-]+)")
HIDL_VERSION = re.compile(r"([0-9]+)\.([0-9]+)(?:-([0-9]+))?")
AIDL_FQNAME = re.compile(r"((?:[A-Za-z_][A-Za-z0-9_]*\.)*[A-Za-z_][A-Za-z0-9_]*)/([A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+)*)")


def hidl_version_is_declared(fq_version, declared_versions):
    match = re.fullmatch(r"([0-9]+)\.([0-9]+)", fq_version)
    if not match:
        return False
    major, minor = map(int, match.groups())
    for declared in declared_versions:
        version_match = HIDL_VERSION.fullmatch(declared)
        if not version_match:
            continue
        declared_major, minimum, maximum = version_match.groups()
        maximum = int(maximum) if maximum is not None else int(minimum)
        if major == int(declared_major) and int(minimum) <= minor <= maximum:
            return True
    return False


def audit(path, expected_type):
    errors = []
    try:
        root = ET.parse(path).getroot()
    except (OSError, ET.ParseError) as error:
        return [f"{path}: XML cannot be parsed: {error}"]
    if root.tag not in {"manifest", "compatibility-matrix"}:
        return [f"{path}: unexpected VINTF root element {root.tag!r}"]
    if root.get("type") != expected_type:
        errors.append(f"{path}: expected type={expected_type!r}")
    version = root.get("version")
    if not version or not re.fullmatch(r"[0-9]+\.[0-9]+", version):
        errors.append(f"{path}: missing or malformed VINTF document version")
    if root.tag == "manifest" and not root.get("target-level", "").isdigit():
        errors.append(f"{path}: device manifest requires a numeric target-level")

    for index, hal in enumerate(root.findall("hal"), 1):
        prefix = f"{path}: HAL #{index}"
        name = hal.findtext("name")
        fmt = hal.get("format")
        if not name or not re.fullmatch(r"[A-Za-z0-9_.]+", name):
            errors.append(f"{prefix}: missing or invalid HAL name")
        if fmt not in {"hidl", "aidl", "native"}:
            errors.append(f"{prefix}: unsupported or missing HAL format {fmt!r}")
        optional = hal.get("optional")
        if optional not in {None, "true", "false"}:
            errors.append(f"{prefix}: optional must be true or false")

        declared_versions = [node.text.strip() for node in hal.findall("version")
                             if node.text and node.text.strip()]
        if len(declared_versions) != len(set(declared_versions)):
            errors.append(f"{prefix}: duplicate HAL version declaration")
        interfaces = {}
        for interface in hal.findall("interface"):
            interface_name = interface.findtext("name")
            instances = [node.text.strip() for node in interface.findall("instance")
                         if node.text and node.text.strip()]
            if not interface_name:
                errors.append(f"{prefix}: interface is missing its name")
                continue
            if interface_name in interfaces:
                errors.append(f"{prefix}: duplicate interface declaration {interface_name}")
                continue
            if len(instances) != len(set(instances)):
                errors.append(f"{prefix}: duplicate instance in interface {interface_name}")
            interfaces[interface_name] = set(instances)

        fqnames = [node.text.strip() for node in hal.findall("fqname")
                   if node.text and node.text.strip()]
        if len(fqnames) != len(set(fqnames)):
            errors.append(f"{prefix}: duplicate fqname declaration")
        for fqname in fqnames:
            if fmt == "hidl":
                match = FQNAME.fullmatch(fqname)
                if not match:
                    errors.append(f"{prefix}: malformed HIDL fqname {fqname!r}")
                    continue
                fq_version, interface_name, instance = match.groups()
                if declared_versions and not hidl_version_is_declared(fq_version, declared_versions):
                    errors.append(f"{prefix}: fqname {fqname!r} uses version {fq_version} outside the declared HAL version list")
            elif fmt == "aidl":
                match = AIDL_FQNAME.fullmatch(fqname)
                if not match:
                    errors.append(f"{prefix}: malformed AIDL fqname {fqname!r}")
                    continue
                interface_name, instance = match.groups()
            else:
                continue
            if interfaces and interface_name not in interfaces:
                errors.append(f"{prefix}: fqname {fqname!r} has no matching interface declaration")
            elif interface_name in interfaces and instance not in interfaces[interface_name]:
                errors.append(f"{prefix}: fqname {fqname!r} has no matching instance declaration")
        if root.tag == "compatibility-matrix" and fmt == "hidl" and not declared_versions:
            errors.append(f"{prefix}: HIDL matrix HAL must declare at least one version")
        if root.tag == "compatibility-matrix" and not interfaces:
            errors.append(f"{prefix}: compatibility-matrix HAL must declare an interface")

    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--device-matrix", type=Path, required=True)
    parser.add_argument("--framework-matrix", type=Path, required=True)
    args = parser.parse_args()
    checks = (
        (args.manifest, "device"),
        (args.device_matrix, "framework"),
        (args.framework_matrix, "framework"),
    )
    errors = []
    for path, expected_type in checks:
        errors.extend(audit(path, expected_type))
    if errors:
        for error in errors:
            print("[BLOCKER] " + error)
        return 1
    print("VINTF XML structure and HIDL fqname consistency checks passed.")
    print("[INFO] This does not replace AOSP checkvintf, framework-matrix compatibility, or on-device HAL validation.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Fail-closed custody and integrity check for AETHER AVB release keys.

The checker never copies, prints, or modifies key material. Passing it proves
only that local private-key files are parseable and protected; it cannot prove
that the Nord 2 bootloader trusts their public keys.
"""
import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

EXPECTED_BITS = {
    "top": 4096,
    "recovery": 2048,
    "vbmeta_system": 2048,
    "vbmeta_vendor": 2048,
}
BIT_RE = re.compile(r"(?:Private-Key|RSA Private-Key): \((\d+) bit")


def inspect_key(role, raw_path, source_root):
    path = Path(raw_path).expanduser()
    if not path.is_absolute():
        path = Path.cwd() / path
    if path.is_symlink():
        return False, f"{role}: symlink key paths are not accepted"
    try:
        absolute = Path(os.path.abspath(path))
        resolved = path.resolve(strict=True)
        stat = resolved.stat()
    except OSError as error:
        return False, f"{role}: cannot access key file ({error})"
    if absolute != resolved:
        return False, f"{role}: symlinked path components are not accepted"
    if not resolved.is_file():
        return False, f"{role}: key path is not a regular file"
    try:
        resolved.relative_to(source_root)
        return False, f"{role}: private key must be outside the source checkout"
    except ValueError:
        pass
    if stat.st_uid != os.geteuid():
        return False, f"{role}: key file is not owned by the current build user"
    if (stat.st_mode & 0o777) not in (0o400, 0o600):
        return False, f"{role}: key permissions must be owner-read-only (0400) or owner read/write (0600)"
    try:
        parent_stat = resolved.parent.stat()
    except OSError as error:
        return False, f"{role}: cannot inspect key directory ({error})"
    if parent_stat.st_uid != os.geteuid() or (parent_stat.st_mode & 0o022):
        return False, f"{role}: key directory must be owned by the build user and not group/world-writable"
    if stat.st_nlink != 1:
        return False, f"{role}: hard-linked key files are not accepted"
    if stat.st_size < 256:
        return False, f"{role}: key file is unexpectedly small"
    try:
        result = subprocess.run(
            ["openssl", "pkey", "-in", str(resolved), "-text", "-noout"],
            check=True, capture_output=True, text=True, input="", timeout=20,
        )
    except (OSError, subprocess.SubprocessError) as error:
        return False, f"{role}: OpenSSL could not validate the private key ({error})"
    text = result.stdout + result.stderr
    if "modulus:" not in text.lower():
        return False, f"{role}: key is not an RSA private key"
    match = BIT_RE.search(text)
    if not match:
        return False, f"{role}: RSA key size could not be identified"
    bits = int(match.group(1))
    if bits != EXPECTED_BITS[role]:
        return False, f"{role}: expected RSA-{EXPECTED_BITS[role]}, found RSA-{bits}"
    return True, f"{role}: protected RSA-{bits} private key validated"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-root", required=True, type=Path)
    parser.add_argument("--board-config", required=True, type=Path)
    parser.add_argument("--key", action="append", default=[], metavar="ROLE=PATH")
    args = parser.parse_args()

    source_root = args.source_root.resolve()
    if not source_root.is_dir():
        print("[BLOCKER] source root is not a directory")
        return 2

    board_config = args.board_config
    if not board_config.is_absolute():
        board_config = source_root / board_config
    try:
        make_text = board_config.read_text(encoding="utf-8")
    except OSError as error:
        print(f"[BLOCKER] cannot read BoardConfig.mk ({error})")
        return 2
    logical = re.sub(r"\\\\\\n[ \\t]*", " ", make_text)
    board_values = {}
    for line in logical.splitlines():
        match = re.match(r"^\\s*(BOARD_AVB_[A-Z0-9_]+)\\s*(?::=|=)\\s*(.*?)\\s*(?:#.*)?$", line)
        if match:
            board_values[match.group(1)] = match.group(2).strip()

    supplied = {}
    for item in args.key:
        if "=" not in item:
            print(f"[BLOCKER] invalid --key value: {item}")
            return 2
        role, path = item.split("=", 1)
        if role not in EXPECTED_BITS or role in supplied or not path:
            print(f"[BLOCKER] unknown, duplicate, or empty key role: {role}")
            return 2
        supplied[role] = path

    missing = sorted(set(EXPECTED_BITS) - set(supplied))
    if missing:
        print("[BLOCKER] missing AVB release key role(s): " + ", ".join(missing))
        return 1

    board_roles = {
        "top": ("BOARD_AVB_KEY_PATH", "BOARD_AVB_ALGORITHM", "SHA256_RSA4096"),
        "recovery": ("BOARD_AVB_RECOVERY_KEY_PATH", "BOARD_AVB_RECOVERY_ALGORITHM", "SHA256_RSA2048"),
        "vbmeta_system": ("BOARD_AVB_VBMETA_SYSTEM_KEY_PATH", "BOARD_AVB_VBMETA_SYSTEM_ALGORITHM", "SHA256_RSA2048"),
        "vbmeta_vendor": ("BOARD_AVB_VBMETA_VENDOR_KEY_PATH", "BOARD_AVB_VBMETA_VENDOR_ALGORITHM", "SHA256_RSA2048"),
    }
    for role, raw_path in supplied.items():
        path_variable, algorithm_variable, expected_algorithm = board_roles[role]
        configured_path = board_values.get(path_variable)
        configured_algorithm = board_values.get(algorithm_variable)
        if not configured_path:
            print(f"[BLOCKER] BoardConfig.mk does not define {path_variable}")
            return 1
        if configured_algorithm != expected_algorithm:
            print(f"[BLOCKER] {algorithm_variable} must be {expected_algorithm}")
            return 1
        configured = Path(configured_path).expanduser()
        if not configured.is_absolute():
            configured = source_root / configured
        try:
            if configured.resolve(strict=True) != Path(raw_path).expanduser().resolve(strict=True):
                print(f"[BLOCKER] {role}: supplied key path does not match {path_variable} in BoardConfig.mk")
                return 1
        except OSError:
            print(f"[BLOCKER] {role}: configured or supplied key path cannot be resolved")
            return 1

    identities = {}
    for role, raw_path in supplied.items():
        try:
            key_path = Path(raw_path).expanduser().resolve(strict=True)
            key_stat = key_path.stat()
        except OSError:
            continue
        identity = (key_stat.st_dev, key_stat.st_ino)
        if identity in identities:
            print(f"[BLOCKER] {role} and {identities[identity]} reuse the same private key file")
            return 1
        identities[identity] = role

    failures = 0
    print("AETHER AVB release-key custody check")
    for role in EXPECTED_BITS:
        ok, message = inspect_key(role, supplied[role], source_root)
        print(("[PASS] " if ok else "[BLOCKER] ") + message)
        failures += not ok
    if failures:
        print(f"[BLOCKER] {failures} key custody/integrity check(s) failed")
        return 1
    print("[PASS] All required AVB private keys passed local custody checks.")
    print("[UNVERIFIED] Bootloader trust anchor, public-key acceptance, descriptor chain, rollback indices and image bootability still require device/build evidence.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

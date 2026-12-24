#!/usr/bin/env python3
"""Audit hard-coded recovery/OTA image writes against source and device evidence."""
import argparse
import datetime
import hashlib
import importlib.util
import json
import re
import sys
from pathlib import Path

WRITE_RE = re.compile(
    r'AddImage\s*\(\s*info\s*,\s*"([^"]+)"\s*,\s*"([^"]+)"\s*,\s*incremental\s*\)'
)
BY_NAME_RE = re.compile(r"/dev/block/by-name/([A-Za-z0-9_]+)")
AVB_RE = re.compile(r"\bavb(?:=([A-Za-z0-9_]+))?\b")
APPEND_EXTRA_LITERAL_RE = re.compile(r"""AppendExtra\s*\(\s*(['"])(.*?)\1""", re.DOTALL)
APPEND_EXTRA_CALL_RE = re.compile(r"\bAppendExtra\s*\(")
EXPECTED_WRITE_TEMPLATE = 'package_extract_file("%s", "%s");'
EXPECTED_OTA_IMAGES = {
    "dtbo.img": "dtbo",
    "vbmeta.img": "vbmeta",
    "vbmeta_system.img": "vbmeta_system",
    "vbmeta_vendor.img": "vbmeta_vendor",
}
EXPECTED_LOGICAL_MOUNTS = {"system", "system_ext", "vendor", "product", "odm"}




def read_inventory(path):
    raw_text = Path(path).read_text(encoding="utf-8")
    if raw_text.lstrip().startswith("{"):
        try:
            data = json.loads(raw_text)
        except json.JSONDecodeError as error:
            raise ValueError(f"partition inventory JSON is invalid: {error}") from error
        if not isinstance(data, dict) or data.get("schema_version") != 2:
            raise ValueError("partition inventory JSON schema_version must be 2")
        if data.get("device_codename") != "denniz":
            raise ValueError("partition inventory is not identified as Nord 2 denniz")
        if data.get("fastboot_product") != "oplus6893":
            raise ValueError("partition inventory fastboot product must be oplus6893")
        if str(data.get("bootloader_unlocked", "")).lower() not in {"yes", "true", "1"}:
            raise ValueError("partition inventory must confirm bootloader_unlocked=yes")
        if str(data.get("bootloader_secure", "")).lower() not in {"yes", "true", "1"}:
            raise ValueError("partition inventory must confirm bootloader_secure=yes")
        if str(data.get("fastboot_is_userspace", "")).lower() not in {"no", "false", "0"}:
            raise ValueError("partition inventory must come from bootloader fastboot, not fastbootd")
        current_slot = str(data.get("current_slot", "")).lower()
        if current_slot not in {"none", "n/a", "not-applicable"}:
            raise ValueError("partition inventory must explicitly confirm no A/B current slot for the current recovery-OTA configuration")
        if data.get("slot_topology") != "a-only":
            raise ValueError("partition inventory must confirm A-only partition topology")
        if data.get("release_ready") is not True:
            raise ValueError("partition inventory release_ready must be true")
        direct = data.get("direct_partitions")
        logical = data.get("logical_partitions")
        if not isinstance(direct, list) or not isinstance(logical, list):
            raise ValueError("partition inventory must contain direct_partitions and logical_partitions arrays")
        super_devices = data.get("super_block_devices")
        if (not isinstance(super_devices, list)
                or not all(isinstance(name, str) and re.fullmatch(r"[A-Za-z0-9_]+", name)
                           for name in super_devices)
                or "super" not in super_devices):
            raise ValueError("partition inventory must identify the super block device")
        if len(super_devices) != len(set(super_devices)):
            raise ValueError("partition inventory contains duplicate super block devices")
        if not set(super_devices).issubset(set(direct) if isinstance(direct, list) else set()):
            raise ValueError("super block devices must also be listed as direct partitions")
        super_sizes = data.get("super_block_device_sizes_bytes")
        if (not isinstance(super_sizes, dict)
                or set(super_sizes) != set(super_devices)
                or any(not isinstance(size, int) or isinstance(size, bool) or size <= 0
                       for size in super_sizes.values())):
            raise ValueError("partition inventory must include positive byte sizes for exactly the listed super block devices")
        group_sizes = data.get("logical_partition_group_sizes_bytes")
        if (not isinstance(group_sizes, dict)
                or not isinstance(group_sizes.get("main"), int)
                or isinstance(group_sizes.get("main"), bool)
                or group_sizes.get("main", 0) <= 0):
            raise ValueError("partition inventory must include a positive maximum size for the main logical partition group")
        if group_sizes["main"] > super_sizes["super"]:
            raise ValueError("main logical partition group maximum exceeds the super block-device size")
        if not all(isinstance(name, str) and re.fullmatch(r"[A-Za-z0-9_]+", name)
                   for name in list(direct) + list(logical)):
            raise ValueError("partition inventory contains invalid partition names")
        if len(direct) != len(set(direct)) or len(logical) != len(set(logical)):
            raise ValueError("partition inventory contains duplicate direct or logical partition names")
        if set(direct) & set(logical):
            raise ValueError("partition inventory classifies a partition as both direct and logical")
        names = set(direct) | set(logical)
        required_direct = {
            "boot", "recovery", "dtbo", "vbmeta", "vbmeta_system",
            "vbmeta_vendor", "super", "userdata", "metadata", "misc",
        }
        required_logical = {"system", "system_ext", "vendor", "product", "odm"}
        if not required_direct.issubset(set(direct)):
            raise ValueError("partition inventory is missing required direct partitions")
        if not required_logical.issubset(set(logical)):
            raise ValueError("partition inventory is missing required logical partitions")
        super_sizes = data.get("super_block_device_sizes_bytes")
        if not isinstance(super_sizes, dict):
            raise ValueError("partition inventory super_block_device_sizes_bytes must be an object")
        super_size = super_sizes.get("super")
        if not isinstance(super_size, int) or isinstance(super_size, bool) or super_size <= 0:
            raise ValueError("partition inventory is missing a positive byte size for the super block device")
        partition_sizes = data.get("partition_sizes_bytes")
        if not isinstance(partition_sizes, dict):
            raise ValueError("partition inventory must include partition_sizes_bytes")
        if not set(partition_sizes).issubset(set(direct)):
            raise ValueError("partition inventory has sizes for partitions absent from direct_partitions")
        required_sized = required_direct - {"super"}
        for partition in required_sized:
            size = partition_sizes.get(partition)
            if not isinstance(size, int) or isinstance(size, bool) or size <= 0:
                raise ValueError(f"partition inventory has no positive integer byte size for {partition}")
        evidence = data.get("evidence_sha256", {})
        if not isinstance(evidence, dict) or any(
            not isinstance(evidence.get(key), str)
            or not re.fullmatch(r"[0-9a-f]{64}", evidence[key])
            for key in ("fastboot_getvar_all", "lpdump")
        ):
            raise ValueError("partition inventory evidence_sha256 must contain valid fastboot and lpdump digests")
        captured = data.get("captured_at_utc")
        if not isinstance(captured, str):
            raise ValueError("partition inventory captured_at_utc is missing")
        try:
            captured_at = datetime.datetime.fromisoformat(captured.replace("Z", "+00:00"))
        except ValueError as error:
            raise ValueError("partition inventory captured_at_utc must be ISO-8601") from error
        if captured_at.tzinfo is None:
            raise ValueError("partition inventory captured_at_utc must include a timezone")
        age = datetime.datetime.now(datetime.timezone.utc) - captured_at.astimezone(datetime.timezone.utc)
        if age.total_seconds() < 0 or age > datetime.timedelta(days=30):
            raise ValueError("partition inventory must be captured within the last 30 days")
        return names, "json", data

    names = set()
    for raw in raw_text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if ":" in line:
            key, value = line.split(":", 1)
            if key.strip() in {"partition", "partition-name", "partition-size"}:
                line = value.strip().split()[0] if value.strip() else ""
        token = line.split()[0] if line else ""
        token = token.removeprefix("/dev/block/by-name/")
        if token and re.fullmatch(r"[A-Za-z0-9_]+", token):
            names.add(token)
    return names, "text", None

def read_board_sizes(*paths):
    values = {}
    for path in paths:
        if path is None:
            continue
        text = Path(path).read_text(encoding="utf-8")
        logical = re.sub(r"\\\n[ \t]*", " ", text)
        for line in logical.splitlines():
            match = re.match(r"^\s*((?:BOARD_[A-Z0-9_]+)|AB_OTA_UPDATER)\s*(?::=|=)\s*(.*?)\s*(?:#.*)?$", line)
            if match:
                values[match.group(1)] = match.group(2).strip()
    return values


def verify_source_evidence(inventory, fastboot_path, lpdump_path):
    errors = []
    if not fastboot_path or not lpdump_path:
        return ["release mode requires both raw fastboot and lpdump evidence files"]
    for path in (fastboot_path, lpdump_path):
        if not path.is_file():
            errors.append(f"raw device evidence file is missing: {path}")
    if errors:
        return errors

    expected = inventory.get("evidence_sha256", {})
    for key, path in (("fastboot_getvar_all", fastboot_path), ("lpdump", lpdump_path)):
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if digest != expected.get(key):
            errors.append(f"raw evidence digest mismatch: {key}")

    helper = Path(__file__).with_name("aether-capture-partition-inventory.py")
    spec = importlib.util.spec_from_file_location("aether_partition_capture", helper)
    if spec is None or spec.loader is None:
        return errors + ["partition capture parser could not be loaded"]
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    sizes, variables = module.parse_fastboot(fastboot_path)
    logical, block_devices, block_device_sizes, group_sizes = module.parse_lpdump(lpdump_path)
    direct = set(sizes) | block_devices
    if direct != set(inventory.get("direct_partitions", [])):
        errors.append("direct partition list does not match raw fastboot/lpdump evidence")
    if logical != set(inventory.get("logical_partitions", [])):
        errors.append("logical partition list does not match raw lpdump evidence")
    if block_devices != set(inventory.get("super_block_devices", [])):
        errors.append("super block-device list does not match raw lpdump evidence")
    if block_device_sizes != inventory.get("super_block_device_sizes_bytes"):
        errors.append("super block-device sizes do not match raw lpdump evidence")
    if group_sizes != inventory.get("logical_partition_group_sizes_bytes"):
        errors.append("logical partition group sizes do not match raw lpdump evidence")
    if sizes != inventory.get("partition_sizes_bytes"):
        errors.append("partition sizes do not match raw fastboot getvar evidence")
    if variables.get("product") != inventory.get("fastboot_product"):
        errors.append("fastboot product does not match raw fastboot evidence")
    if variables.get("unlocked") != inventory.get("bootloader_unlocked"):
        errors.append("bootloader unlocked state does not match raw fastboot evidence")
    if variables.get("secure") != inventory.get("bootloader_secure"):
        errors.append("bootloader secure state does not match raw fastboot evidence")
    if variables.get("is-userspace") != inventory.get("fastboot_is_userspace"):
        errors.append("fastboot mode does not match raw fastboot evidence")
    if (variables.get("current-slot") or "none") != inventory.get("current_slot"):
        errors.append("current-slot state does not match raw fastboot evidence")
    return errors

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("releasetools", type=Path)
    parser.add_argument("fstab", type=Path)
    parser.add_argument("--partition-inventory", type=Path)
    parser.add_argument("--board-config", type=Path)
    parser.add_argument("--device-config", type=Path)
    parser.add_argument("--fastboot-evidence", type=Path)
    parser.add_argument("--lpdump-evidence", type=Path)
    parser.add_argument("--release", action="store_true")
    args = parser.parse_args()

    source = args.releasetools.read_text(encoding="utf-8")
    fstab = args.fstab.read_text(encoding="utf-8")
    if "AETHER OTA disabled:" in source and "raise RuntimeError" in source:
        print("AETHER recovery/OTA partition audit")
        print("[SAFE-DISABLED] OTA generation is deliberately disabled pending DN2101 A.20 partition and AVB evidence.")
        if args.release:
            print("[BLOCKER] release OTA cannot be generated while the fail-closed policy is active")
            return 1
        print("[PASS] no direct partition image writes are emitted by the current releasetools")
        return 0

    writes = WRITE_RE.findall(source)
    if not writes:
        print("[BLOCKER] No literal AddImage() destinations could be parsed")
        return 2

    unmodeled_writes = []
    append_extra_calls = len(APPEND_EXTRA_CALL_RE.findall(source))
    append_extra_literals = list(APPEND_EXTRA_LITERAL_RE.finditer(source))
    expected_templates = sum(
        match.group(2).strip() == EXPECTED_WRITE_TEMPLATE
        for match in append_extra_literals
    )
    if append_extra_calls != 2 or expected_templates != 1:
        unmodeled_writes.append(
            f"AppendExtra call topology changed (calls={append_extra_calls}, "
            f"reviewed AddImage templates={expected_templates})"
        )
    for match in append_extra_literals:
        payload = match.group(2).strip()
        if any(token in payload for token in (
                "package_extract_file", "block_image_update", "write_raw_image",
                "flash_image", "apply_patch")) and payload != EXPECTED_WRITE_TEMPLATE:
            unmodeled_writes.append(payload)

    blockers = 0
    if unmodeled_writes:
        print("[BLOCKER] OTA releasetools contains unmodeled direct write commands outside the reviewed AddImage template:")
        for payload in unmodeled_writes:
            print("  " + payload)
        blockers += len(unmodeled_writes)
    image_names = [image for image, _ in writes]
    if len(image_names) != len(set(image_names)):
        print("[BLOCKER] duplicate OTA image AddImage() entries were found")
        blockers += 1
    if set(image_names) != set(EXPECTED_OTA_IMAGES):
        print("[BLOCKER] OTA image set differs from the four reviewed boot-chain images: "
              + ", ".join(sorted(set(image_names) ^ set(EXPECTED_OTA_IMAGES))))
        blockers += 1

    declared = set(BY_NAME_RE.findall(fstab))
    avb_refs = {value for value in AVB_RE.findall(fstab) if value}
    fstab_logical_sources = set()
    has_default_avb = False
    for raw in fstab.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        fields = line.split()
        if fields and fields[0] in EXPECTED_LOGICAL_MOUNTS:
            fstab_logical_sources.add(fields[0])
        for avb_match in AVB_RE.finditer(line):
            if not avb_match.group(1):
                has_default_avb = True
    inventory = None
    inventory_format = None
    inventory_data = None
    inventory_error = None
    if args.partition_inventory:
        try:
            inventory, inventory_format, inventory_data = read_inventory(args.partition_inventory)
        except (OSError, ValueError) as error:
            inventory_error = str(error)

    print("AETHER recovery/OTA partition audit")
    print(f"  OTA image writes: {len(writes)}")
    print(f"  fstab by-name declarations: {', '.join(sorted(declared)) or '<none>'}")
    print(f"  fstab AVB chain references: {', '.join(sorted(avb_refs)) or '<none>'}")
    if inventory_error:
        print(f"[BLOCKER] {inventory_error}")
        blockers += 1
    if inventory is not None and inventory_data is not None:
        missing_mounts = EXPECTED_LOGICAL_MOUNTS - fstab_logical_sources
        if missing_mounts:
            print("[BLOCKER] fstab is missing logical partition mount sources: "
                  + ", ".join(sorted(missing_mounts)))
            blockers += 1
        if not fstab_logical_sources.issubset(set(inventory_data.get("logical_partitions", []))):
            print("[BLOCKER] fstab references logical partitions absent from device lpdump inventory")
            blockers += 1
        missing_direct = declared - inventory
        if missing_direct:
            print("[BLOCKER] fstab by-name declarations absent from device inventory: "
                  + ", ".join(sorted(missing_direct)))
            blockers += 1
        required_avb_refs = set(avb_refs)
        if has_default_avb:
            required_avb_refs.add("vbmeta")
        if not required_avb_refs.issubset(inventory):
            print("[BLOCKER] fstab AVB chain references partitions absent from device inventory")
            blockers += 1
    if args.release and inventory_format != "json":
        print("[BLOCKER] release mode requires a verified JSON inventory from a fastboot/lpdump capture")
        blockers += 1
    if args.release and (args.board_config is None or args.device_config is None):
        print("[BLOCKER] release mode requires BoardConfig.mk and device.mk for partition-size and OTA-mode comparison")
        blockers += 1
    if args.board_config is not None or args.device_config is not None:
        try:
            board_sizes = read_board_sizes(args.board_config, args.device_config)
        except OSError as error:
            print(f"[BLOCKER] cannot read BoardConfig.mk: {error}")
            blockers += 1
            board_sizes = {}
        if inventory_data is not None:
            size_map = {
                "boot": "BOARD_BOOTIMAGE_PARTITION_SIZE",
                "recovery": "BOARD_RECOVERYIMAGE_PARTITION_SIZE",
                "dtbo": "BOARD_DTBOIMG_PARTITION_SIZE",
                "userdata": "BOARD_USERDATAIMAGE_PARTITION_SIZE",
                "super": "BOARD_SUPER_PARTITION_SIZE",
                "main": "BOARD_MAIN_SIZE",
            }
            sizes = inventory_data.get("partition_sizes_bytes", {})

            ota_flag = board_sizes.get("AB_OTA_UPDATER")
            slot = str(inventory_data.get("current_slot", "")).lower()
            if ota_flag is None:
                print("[BLOCKER] BoardConfig.mk does not declare AB_OTA_UPDATER")
                blockers += 1
            elif ota_flag.strip().lower() in {"false", "0", "no"} and slot not in {"none", "n/a", "not-applicable"}:
                print(f"[BLOCKER] BoardConfig selects non-A/B OTA but device current-slot is {slot}")
                blockers += 1
            elif ota_flag.strip().lower() in {"true", "1", "yes"} and slot not in {"a", "b"}:
                print(f"[BLOCKER] BoardConfig selects A/B OTA but device current-slot is {slot}")
                blockers += 1
            elif ota_flag.strip().lower() not in {"false", "0", "no", "true", "1", "yes"}:
                print(f"[BLOCKER] Unrecognized AB_OTA_UPDATER value: {ota_flag}")
                blockers += 1
            else:
                print(f"[OTA-MODE MATCH] AB_OTA_UPDATER={ota_flag.strip()} matches current-slot={slot}")
            for partition, variable in size_map.items():
                configured = board_sizes.get(variable)
                actual = (inventory_data.get("super_block_device_sizes_bytes", {}).get("super")
                          if partition == "super" else
                          inventory_data.get("logical_partition_group_sizes_bytes", {}).get("main")
                          if partition == "main" else
                          sizes.get(partition) if isinstance(sizes, dict) else None)
                try:
                    expected = int(configured, 0) if configured else None
                except ValueError:
                    expected = None
                if expected is None:
                    print(f"[BLOCKER] BoardConfig.mk has no valid {variable}")
                    blockers += 1
                elif actual != expected:
                    print(f"[BLOCKER] {partition} size mismatch: device={actual}, BoardConfig={expected}")
                    blockers += 1
                else:
                    print(f"[PARTITION-SIZE MATCH] {partition}: {actual} bytes")
            super_size = inventory_data.get("super_block_device_sizes_bytes", {}).get("super")
            main_group_size = inventory_data.get("logical_partition_group_sizes_bytes", {}).get("main")
            if isinstance(super_size, int) and isinstance(main_group_size, int) and main_group_size > super_size:
                print(f"[BLOCKER] main logical group maximum ({main_group_size}) exceeds super block-device size ({super_size})")
                blockers += 1
            try:
                expected_super_size = int(board_sizes.get("BOARD_SUPER_PARTITION_SIZE", ""), 0)
            except ValueError:
                expected_super_size = None
            if expected_super_size is None:
                print("[BLOCKER] BoardConfig.mk has no valid BOARD_SUPER_PARTITION_SIZE")
                blockers += 1
            elif super_size != expected_super_size:
                print(f"[BLOCKER] super size mismatch: device={super_size}, BoardConfig={expected_super_size}")
                blockers += 1
            else:
                print(f"[PARTITION-SIZE MATCH] super: {super_size} bytes")

    if args.release and inventory_data is not None:
        evidence_errors = verify_source_evidence(
            inventory_data, args.fastboot_evidence, args.lpdump_evidence
        )
        for error in evidence_errors:
            print(f"[BLOCKER] {error}")
            blockers += 1
    elif (args.fastboot_evidence is None) != (args.lpdump_evidence is None):
        print("[BLOCKER] fastboot and lpdump evidence files must be supplied together")
        blockers += 1
    elif inventory_data is not None and args.fastboot_evidence and args.lpdump_evidence:
        evidence_errors = verify_source_evidence(
            inventory_data, args.fastboot_evidence, args.lpdump_evidence
        )
        for error in evidence_errors:
            print(f"[BLOCKER] {error}")
            blockers += 1

    for image, destination in writes:
        match = BY_NAME_RE.search(destination)
        if not match:
            print(f"[BLOCKER] {image}: unsupported destination syntax {destination}")
            blockers += 1
            continue
        partition = match.group(1)
        expected_partition = EXPECTED_OTA_IMAGES.get(image)
        if expected_partition is not None and partition != expected_partition:
            print(f"[BLOCKER] {image} destination mismatch: expected {expected_partition}, found {partition}")
            blockers += 1
        fstab_state = "direct fstab by-name entry" if partition in declared else (
            "AVB chain reference only" if partition in avb_refs else "no fstab reference"
        )
        if inventory is None:
            print(f"[UNVERIFIED] {image} -> {partition}: {fstab_state}; no verified device partition inventory supplied")
            blockers += 1
        elif partition not in inventory:
            print(f"[BLOCKER] {image} -> {partition}: absent from supplied device partition inventory")
            blockers += 1
        else:
            print(f"[DEVICE-INVENTORY MATCH] {image} -> {partition}; fstab: {fstab_state}")

    if "OTA_InstallEnd(info, True)" not in source or "OTA_InstallEnd(info, False)" not in source:
        print("[BLOCKER] Full and incremental OTA hooks were not both found")
        blockers += 1
    if "Patching {} image unconditionally" not in source:
        print("[BLOCKER] Unconditional image-write behavior could not be identified")
        blockers += 1

    if args.release and (inventory is None or inventory_format != "json"
                         or args.board_config is None
                         or args.fastboot_evidence is None or args.lpdump_evidence is None
                         or blockers):
        print(f"[BLOCKER] OTA release validation failed ({blockers} unresolved item(s))")
        return 1
    if blockers:
        print(f"[REVIEW] {blockers} partition destination(s) remain unverified")
        return 0
    print("All OTA image destinations match the supplied device partition inventory.")
    return 0

if __name__ == "__main__":
    sys.exit(main())

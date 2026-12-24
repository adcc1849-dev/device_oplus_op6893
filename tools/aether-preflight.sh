#!/usr/bin/env bash
#
# AETHER OS 27.3.1 — source-tree preflight
# SPDX-License-Identifier: Apache-2.0
#
# Run from an initialized Android source tree:
#   TARGET_PRODUCT=aether_op6893 bash device/oplus/op6893/tools/aether-preflight.sh
#
# This is a static guardrail, not a build or device-compatibility test.

set -u

DEVICE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TOP="$(cd "${DEVICE_DIR}/../../.." && pwd)"
PRODUCT="aether_op6893"
ERRORS=0
WARNINGS=0

pass() { printf '[PASS] %s\n' "$1"; }
fail() { printf '[FAIL] %s\n' "$1"; ERRORS=$((ERRORS + 1)); }
warn() { printf '[WARN] %s\n' "$1"; WARNINGS=$((WARNINGS + 1)); }

RELEASE_MODE="${AETHER_RELEASE:-0}"
if [ "$RELEASE_MODE" != "0" ] && [ "$RELEASE_MODE" != "1" ]; then
    fail "AETHER_RELEASE must be 0 or 1"
fi
if [ "$RELEASE_MODE" = "1" ] && [ "${AETHER_AVB_RELEASE:-0}" != "1" ]; then
    fail "AETHER_RELEASE=1 requires AETHER_AVB_RELEASE=1 and the complete AVB trust-chain checks"
fi



require_file() {
    if [ -f "$1" ]; then
        pass "Found ${1#"$TOP"/}"
    else
        fail "Missing ${1#"$TOP"/}"
    fi
}

printf 'AETHER OS 27.3.1 preflight\nSource: %s\n' "$TOP"

if [ "${TARGET_PRODUCT:-}" = "$PRODUCT" ]; then
    pass "TARGET_PRODUCT is $PRODUCT"
else
    fail "TARGET_PRODUCT must be $PRODUCT (current: ${TARGET_PRODUCT:-unset})"
fi

require_file "$DEVICE_DIR/aether_op6893.mk"
require_file "$DEVICE_DIR/BoardConfig.mk"
require_file "$DEVICE_DIR/tools/aether-avb-audit.py"
require_file "$DEVICE_DIR/tools/aether-avb-key-custody.py"
require_file "$DEVICE_DIR/tools/aether-camera-provenance-audit.py"
require_file "$DEVICE_DIR/tools/aether-dac-audit.py"
require_file "$DEVICE_DIR/tools/aether-ota-partition-audit.py"
require_file "$DEVICE_DIR/tools/aether-fstab-audit.py"
require_file "$DEVICE_DIR/tools/aether-capture-partition-inventory.py"
require_file "$DEVICE_DIR/tools/aether-kernel-firmware-audit.py"
require_file "$DEVICE_DIR/configs/security/kernel-cve-inventory.schema.json"
require_file "$DEVICE_DIR/proprietary-files.txt"
require_file "$DEVICE_DIR/device.mk"
require_file "$DEVICE_DIR/releasetools.py"
require_file "$DEVICE_DIR/evolution.dependencies"
require_file "$DEVICE_DIR/tools/aether-vendor-provenance-audit.py"
require_file "$TOP/vendor/oplus/op6893/op6893-vendor.mk"

if [ -d "$TOP/vendor/oplus/op6893/.git" ]; then
    if python3 "$DEVICE_DIR/tools/aether-vendor-provenance-audit.py" \
        --vendor-dir "$TOP/vendor/oplus/op6893" $([ "$RELEASE_MODE" = "1" ] && printf '%s' '--release'); then
        pass "Pinned vendor source snapshot and provenance audit completed"
    else
        fail "Vendor source/provenance audit failed"
    fi
else
    fail "vendor/oplus/op6893 is not a Git checkout; exact source revision cannot be verified"
fi
require_file "$DEVICE_DIR/configs/vintf/manifest.xml"
require_file "$DEVICE_DIR/configs/vintf/device_framework_matrix.xml"
require_file "$DEVICE_DIR/configs/vintf/framework_compatibility_matrix.xml"

if command -v python3 >/dev/null 2>&1; then
    if python3 - "$DEVICE_DIR/evolution.dependencies" "$TOP" <<'PY'
import json
import os
import sys

with open(sys.argv[1], encoding="utf-8") as source:
    dependencies = json.load(source)

if not isinstance(dependencies, list) or not dependencies:
    print("Dependency manifest must be a non-empty JSON array")
    raise SystemExit(1)

required = {
    "vendor/oplus/op6893",
    "kernel/oplus/mt6893",
    "hardware/oplus",
    "hardware/mediatek",
    "device/mediatek/sepolicy_vndr",
}
for entry in dependencies:
    if not isinstance(entry, dict):
        print(f"Dependency entry must be an object: {entry!r}")
        raise SystemExit(1)

targets = {entry.get("target_path") for entry in dependencies
           if isinstance(entry.get("target_path"), str)}
missing = sorted(required - targets)
if missing:
    print("Missing required dependency target(s): " + ", ".join(missing))
    raise SystemExit(1)
top = sys.argv[2]
seen = set()
for entry in dependencies:
    for field in ("repository", "branch", "target_path"):
        if not isinstance(entry.get(field), str) or not entry[field].strip():
            print(f"Dependency entry has missing or invalid {field}: {entry!r}")
            raise SystemExit(1)
    target = entry["target_path"]
    normalized = os.path.normpath(target)
    if (not target or normalized in (".", "..")
            or os.path.isabs(target)
            or normalized.startswith(".." + os.sep)
            or normalized != target or "\\" in target):
        print(f"Unsafe or non-normalized dependency target_path: {target!r}")
        raise SystemExit(1)
    if target in seen:
        print(f"Duplicate dependency target_path: {target}")
        raise SystemExit(1)
    seen.add(target)
    if "remote" in entry and (
            not isinstance(entry["remote"], str) or not entry["remote"].strip()):
        print(f"Invalid remote value for {target}: {entry.get('remote')!r}")
        raise SystemExit(1)
    dependency_path = os.path.join(top, target)
    resolved_top = os.path.realpath(top)
    resolved_dependency = os.path.realpath(dependency_path)
    if os.path.commonpath((resolved_top, resolved_dependency)) != resolved_top:
        print(f"Dependency target resolves outside the source tree: {target}")
        raise SystemExit(1)
    if not os.path.isdir(dependency_path):
        print(f"Dependency target is not synced: {target}")
        raise SystemExit(1)
PY
    then
        pass "Dependency manifest is valid and includes required platform repositories"
    else
        fail "Dependency manifest is invalid or incomplete"
    fi
else
    warn "python3 unavailable; dependency manifest validation skipped"
fi

# Parse VINTF XML before build-time compatibility checks. This catches malformed
# manifests/matrices without pretending to validate framework compatibility.
if command -v python3 >/dev/null 2>&1; then
    if python3 - "$DEVICE_DIR/configs/vintf/manifest.xml" \
        "$DEVICE_DIR/configs/vintf/device_framework_matrix.xml" \
        "$DEVICE_DIR/configs/vintf/framework_compatibility_matrix.xml" <<'PY'
import sys
import xml.etree.ElementTree as ET

manifest_path, *matrix_paths = sys.argv[1:]
manifest = ET.parse(manifest_path).getroot()
if manifest.tag != "manifest" or manifest.get("type") != "device":
    print(f"Device VINTF manifest must have <manifest type='device'>: {manifest_path}")
    raise SystemExit(1)
if not manifest.get("version") or not manifest.get("target-level", "").isdigit():
    print(f"Device VINTF manifest needs version and numeric target-level: {manifest_path}")
    raise SystemExit(1)

for path in matrix_paths:
    matrix = ET.parse(path).getroot()
    if matrix.tag != "compatibility-matrix" or matrix.get("type") != "framework":
        print(f"Device-specific framework matrix must have <compatibility-matrix type='framework'>: {path}")
        raise SystemExit(1)
    if not matrix.get("version") or matrix.get("level") is not None:
        print(f"Device-specific framework matrix needs version and must not declare FCM level: {path}")
        raise SystemExit(1)
PY
    then
        pass "VINTF manifest and compatibility matrices are well-formed XML"
    else
        fail "VINTF manifest or compatibility matrix is malformed"
    fi
else
    warn "python3 unavailable; VINTF XML validation skipped"
fi
require_file "$TOP/vendor/oplus/op6893/op6893-vendor.mk"
require_file "$TOP/kernel/oplus/mt6893/Makefile"

if command -v python3 >/dev/null 2>&1; then
    kernel_release_audit=0
    kernel_args=(
        --defconfig "$TOP/kernel/oplus/mt6893/arch/arm64/configs/mt6893_defconfig"
        --kernel-makefile "$TOP/kernel/oplus/mt6893/Makefile"
        --board-config "$DEVICE_DIR/BoardConfig.mk"
    )
    if [ "$RELEASE_MODE" = "1" ]; then
        kernel_inputs_ready=1
        if [ -z "${AETHER_KERNEL_SECURITY_EVIDENCE:-}" ]; then
            fail "AETHER_RELEASE=1 requires AETHER_KERNEL_SECURITY_EVIDENCE"
            kernel_inputs_ready=0
        else
            kernel_args+=(--security-evidence "$AETHER_KERNEL_SECURITY_EVIDENCE")
        fi
        if [ -z "${AETHER_KERNEL_CONFIG:-}" ]; then
            fail "AETHER_RELEASE=1 requires AETHER_KERNEL_CONFIG from the completed kernel build"
            kernel_inputs_ready=0
        else
            kernel_args+=(--kernel-config "$AETHER_KERNEL_CONFIG")
        fi
        kernel_revision="$(awk -F ':=' '/^[[:space:]]*AETHER_KERNEL_SOURCE_REVISION[[:space:]]*:=/ {gsub(/[[:space:]]/, "", $2); print $2; exit}' "$DEVICE_DIR/BoardConfig.mk")"
        if [ -z "$kernel_revision" ]; then
            fail "AETHER_RELEASE=1 requires AETHER_KERNEL_SOURCE_REVISION in BoardConfig.mk"
            kernel_inputs_ready=0
        else
            kernel_args+=(--expected-kernel-commit "$kernel_revision")
        fi
        if [ -z "${AETHER_CVE_INVENTORY:-}" ]; then
            fail "AETHER_RELEASE=1 requires AETHER_CVE_INVENTORY"
            kernel_inputs_ready=0
        else
            kernel_args+=(--cve-inventory "$AETHER_CVE_INVENTORY")
        fi
        if [ -z "${AETHER_VENDOR_MODULE_MANIFEST:-}" ]; then
            fail "AETHER_RELEASE=1 requires AETHER_VENDOR_MODULE_MANIFEST"
            kernel_inputs_ready=0
        else
            kernel_args+=(--vendor-module-manifest "$AETHER_VENDOR_MODULE_MANIFEST")
        fi
        if [ -z "${AETHER_FIRMWARE_MANIFEST:-}" ]; then
            fail "AETHER_RELEASE=1 requires AETHER_FIRMWARE_MANIFEST"
            kernel_inputs_ready=0
        else
            kernel_args+=(--firmware-manifest "$AETHER_FIRMWARE_MANIFEST")
        fi
        if [ -z "${AETHER_SELINUX_POLICY_MANIFEST:-}" ]; then
            fail "AETHER_RELEASE=1 requires AETHER_SELINUX_POLICY_MANIFEST"
            kernel_inputs_ready=0
        else
            kernel_args+=(--selinux-policy-manifest "$AETHER_SELINUX_POLICY_MANIFEST")
        fi
        if [ -z "${AETHER_VINTF_REPORT:-}" ]; then
            fail "AETHER_RELEASE=1 requires AETHER_VINTF_REPORT"
            kernel_inputs_ready=0
        else
            kernel_args+=(--vintf-report "$AETHER_VINTF_REPORT")
        fi
        if [ "$kernel_inputs_ready" -eq 1 ]; then
            kernel_args+=(--kernel-source "$TOP/kernel/oplus/mt6893" --release)
            kernel_release_audit=1
        fi
    fi
    if python3 "$DEVICE_DIR/tools/aether-kernel-firmware-audit.py" "${kernel_args[@]}"; then
        if [ "$kernel_release_audit" -eq 1 ]; then
            pass "Kernel and firmware evidence passed release audit"
        else
            warn "Kernel hardening was inspected; exact CVE, vendor-module and firmware evidence remains required"
        fi
    else
        fail "Kernel/firmware audit found unresolved release blockers or could not parse source evidence"
    fi
else
    warn "python3 unavailable; kernel/firmware audit skipped"
fi

if command -v python3 >/dev/null 2>&1; then
    camera_init="$TOP/vendor/oplus/op6893/proprietary/odm/etc/init/init.camera_update.rc"
    if [ -f "$camera_init" ]; then
        if python3 "$DEVICE_DIR/tools/aether-dac-audit.py" "$DEVICE_DIR/rootdir/etc/init.mt6893.rc" "$camera_init"; then
            pass "MT6893 init DAC audit completed; vendor camera-update permissions remain high-risk review items"
        else
            fail "MT6893 init DAC audit found unreviewed permission changes"
        fi
    else
        if python3 "$DEVICE_DIR/tools/aether-dac-audit.py" "$DEVICE_DIR/rootdir/etc/init.mt6893.rc"; then
            warn "Vendor init.camera_update.rc unavailable; camera tuning file permissions were not audited"
        else
            fail "MT6893 init DAC audit found unreviewed permission changes"
        fi
    fi
else
    warn "python3 unavailable; MT6893 init DAC audit skipped"
fi


if command -v python3 >/dev/null 2>&1; then
    camera_args=("$DEVICE_DIR/proprietary-files.txt" --camera-config "$TOP/vendor/oplus/op6893/proprietary/odm/etc/camera/CameraHWConfiguration.config")
    if [ "$RELEASE_MODE" = "1" ]; then
        camera_args+=(--release)
        if [ -z "${AETHER_CAMERA_COMPATIBILITY_EVIDENCE:-}" ]; then
            fail "AETHER_RELEASE=1 requires AETHER_CAMERA_COMPATIBILITY_EVIDENCE"
        else
            camera_args+=(--compatibility-evidence "$AETHER_CAMERA_COMPATIBILITY_EVIDENCE")
        fi
        if [ -z "${AETHER_CAMERA_RUNTIME_REPORT:-}" ]; then
            fail "AETHER_RELEASE=1 requires AETHER_CAMERA_RUNTIME_REPORT"
        else
            camera_args+=(--runtime-test-report "$AETHER_CAMERA_RUNTIME_REPORT")
        fi
    fi
    if python3 "$DEVICE_DIR/tools/aether-camera-provenance-audit.py" "${camera_args[@]}"; then
        pass "Camera sensor/tuning provenance audit completed; on-device compatibility remains a release evidence gate"
    else
        fail "Camera sensor/tuning provenance or on-device compatibility audit failed"
    fi

fi

if command -v python3 >/dev/null 2>&1; then
    if [ "$RELEASE_MODE" = "1" ]; then
        if python3 "$DEVICE_DIR/tools/aether-fstab-audit.py" "$DEVICE_DIR/rootdir/etc/fstab.mt6893"; then
            pass "fstab has no duplicate mount definitions or malformed option lists"
        else
            fail "fstab conflicts must be resolved against the exact DN2101 A.20 layout before release"
        fi
    else
        python3 "$DEVICE_DIR/tools/aether-fstab-audit.py" "$DEVICE_DIR/rootdir/etc/fstab.mt6893" --report-only
        warn "fstab conflicts remain an A.20 compatibility blocker; release mode will reject them"
    fi
fi

if command -v python3 >/dev/null 2>&1; then
    if python3 "$DEVICE_DIR/tools/aether-avb-audit.py" "$DEVICE_DIR/BoardConfig.mk"; then
        pass "AVB chain configuration was inspected; reported blockers remain release gates"
    else
        fail "AVB static audit could not parse the device configuration"
    fi
else
    warn "python3 unavailable; AVB configuration audit skipped"
fi

if grep -Eq '^WITH_GMS[[:space:]]*:?=[[:space:]]*false' "$DEVICE_DIR/aether_op6893.mk"; then
    pass "GMS is disabled in the AETHER product definition"
else
    fail "AETHER product does not explicitly set WITH_GMS := false"
fi

if grep -Eq 'hotwordenrollment\.(okgoogle|xgoogle)|com\.android\.hotwordenrollment\.common\.util' "$DEVICE_DIR/device.mk"; then
    fail "AETHER device configuration copies Google hotword enrollment components or permission grants"
else
    pass "No Google hotword enrollment components or permission grants are copied"
fi

for residual in \
    "$DEVICE_DIR/sepolicy/private/gmscore_app.te" \
    "$DEVICE_DIR/configs/permissions/privapp-permissions-hotword.xml" \
    "$DEVICE_DIR/configs/permissions/privapp-permissions-xhotword.xml" \
    "$DEVICE_DIR/configs/permissions/com.android.hotwordenrollment.common.util.xml"; do
    if [ -e "$residual" ]; then
        fail "Unused Google-specific policy or permission residue remains: ${residual#"$DEVICE_DIR"/}"
    fi
done
if grep -R -n -E 'gmscore_app|hotwordenrollment\.(okgoogle|xgoogle)|com\.android\.hotwordenrollment\.common\.util' \
    "$DEVICE_DIR/sepolicy" "$DEVICE_DIR/configs/permissions" 2>/dev/null; then
    fail "Google-specific SELinux or hotword permission references remain"
else
    pass "No Google-specific SELinux domain or hotword permission residue remains"
fi

if grep -Eq '^AB_OTA_UPDATER[[:space:]]*:=[[:space:]]*false' "$DEVICE_DIR/device.mk"; then
    pass "Non-A/B OTA model remains selected"
else
    fail "Unexpected OTA mode; re-audit partition and recovery design"
fi

if grep -Fq 'TARGET_OTA_ASSERT_DEVICE := denniz,OP515BL1' "$DEVICE_DIR/BoardConfig.mk"; then
    pass "AETHER OTA assertions include the Nord 2 identifiers"
else
    fail "Nord 2-only AETHER OTA assertion was not found"
fi

if ! grep -Eq '^[[:space:]]*WITH_SU[[:space:]]*:=[[:space:]]*false[[:space:]]*$' "$DEVICE_DIR/aether_op6893.mk"; then
    fail "AETHER must explicitly disable the platform su integration with WITH_SU := false"
else
    pass "Platform su integration is explicitly disabled"
fi

if grep -R -Eiq 'PRODUCT_PACKAGES[[:space:]]*\+=[[:space:]]*adb_root|WITH_SU[[:space:]]*:?=[[:space:]]*true|ro\.debuggable[[:space:]]*=[[:space:]]*1|ro\.secure[[:space:]]*=[[:space:]]*0|persist\.service\.debuggable[[:space:]]*=[[:space:]]*1|persist\.service\.adb\.enable[[:space:]]*=[[:space:]]*1|ro\.adb\.secure[[:space:]]*=[[:space:]]*0|service\.adb\.root[[:space:]]*=[[:space:]]*1|persist\.sys\.root_access[[:space:]]*=[[:space:]]*[1-3]|persist\.sys\.usb\.config[[:space:]]*=.*adb' \
    "$DEVICE_DIR/aether_op6893.mk" "$DEVICE_DIR/device.mk" \
    "$DEVICE_DIR/configs/props" "$DEVICE_DIR/rootdir"; then
    fail "AETHER product/device configuration enables root, debuggable mode, or persistent ADB"
else
    pass "No forced-root, debuggable-build, or persistent-ADB configuration found"
fi

if grep -R -Eiq 'androidboot\.selinux=permissive|(^|[[:space:]])enforcing=0([[:space:]]|$)|setenforce[[:space:]]+0' \
    "$DEVICE_DIR/BoardConfig.mk" "$DEVICE_DIR/aether_op6893.mk" \
    "$DEVICE_DIR/device.mk" "$DEVICE_DIR/configs" "$DEVICE_DIR/rootdir"; then
    fail "AETHER source configuration explicitly requests permissive SELinux"
else
    pass "No explicit permissive SELinux boot argument or init command found"
fi

if grep -Eq '^BOARD_KERNEL_CMDLINE[[:space:]]*:?=.*(^|[[:space:],])enforcing=1([[:space:],]|$)' "$DEVICE_DIR/BoardConfig.mk"; then
    pass "Kernel command line explicitly enables SELinux enforcing mode"
else
    fail "Kernel config enables SELINUX_DEVELOP; BOARD_KERNEL_CMDLINE must pass enforcing=1"
fi

if [ "${AETHER_AVB_RELEASE:-0}" = "1" ]; then
    if python3 "$DEVICE_DIR/tools/aether-avb-audit.py" "$DEVICE_DIR/BoardConfig.mk" --release; then
        pass "AVB configuration passed release static audit"
    else
        fail "AVB configuration contains unresolved release blockers"
    fi
fi

if command -v python3 >/dev/null 2>&1; then
    key_vars=(AETHER_AVB_KEY_TOP AETHER_AVB_KEY_RECOVERY AETHER_AVB_KEY_VBMETA_SYSTEM AETHER_AVB_KEY_VBMETA_VENDOR)
    any_key=0
    missing_keys=()
    for variable in "${key_vars[@]}"; do
        if [ -n "${!variable:-}" ]; then
            any_key=1
        else
            missing_keys+=("$variable")
        fi
    done
    if [ "$any_key" -eq 1 ] || [ "${AETHER_AVB_RELEASE:-0}" = "1" ]; then
        if [ "${#missing_keys[@]}" -ne 0 ]; then
            fail "AVB release key configuration is incomplete: ${missing_keys[*]}"
        else
            key_args=(
                --key "top=${AETHER_AVB_KEY_TOP}"
                --key "recovery=${AETHER_AVB_KEY_RECOVERY}"
                --key "vbmeta_system=${AETHER_AVB_KEY_VBMETA_SYSTEM}"
                --key "vbmeta_vendor=${AETHER_AVB_KEY_VBMETA_VENDOR}"
            )
            if python3 "$DEVICE_DIR/tools/aether-avb-key-custody.py" --source-root "$TOP" --board-config "$DEVICE_DIR/BoardConfig.mk" "${key_args[@]}"; then
                pass "All AVB release keys passed custody and integrity checks"
            else
                fail "AVB release key custody/integrity validation failed"
            fi
        fi
    else
        warn "AVB release keys are not configured; set AETHER_AVB_RELEASE=1 and provide all four AETHER_AVB_KEY_* paths before a release build"
    fi
else
    if [ "${AETHER_AVB_RELEASE:-0}" = "1" ]; then
        fail "python3 is required for AVB release key custody validation"
    else
        warn "python3 unavailable; AVB release key custody validation skipped"
    fi
fi

if grep -Fq 'BOARD_AVB_MAKE_VBMETA_IMAGE_ARGS += --flags 3' "$DEVICE_DIR/BoardConfig.mk"; then
    warn "AVB flags 3 disable verification and hashtree; release signing is blocked"
fi

if grep -Fq 'external/avb/test/data/testkey_rsa2048.pem' "$DEVICE_DIR/BoardConfig.mk"; then
    warn "AOSP test AVB private key path is still configured; never ship this"
fi

# LineageOS build/make 23.2 defaults BOARD_AVB_KEY_PATH to the AOSP
# testkey_rsa4096.pem when the device does not define it.
# Keep userdata on POSIX fsync semantics and avoid unsupported ZRAM writeback.
if [[ -f "$DEVICE_DIR/rootdir/etc/fstab.mt6893" ]]; then
    userdata_line="$(grep -E '^[[:space:]]*/dev/block/by-name/userdata[[:space:]]' "$DEVICE_DIR/rootdir/etc/fstab.mt6893" || true)"
    if [[ -z "$userdata_line" ]] || ! grep -Fq 'fsync_mode=posix' <<< "$userdata_line" || grep -Fq 'fsync_mode=nobarrier' <<< "$userdata_line"; then
        fail "userdata must use F2FS POSIX fsync semantics"
    else
        pass "userdata F2FS fsync policy is POSIX"
    fi
    zram_line="$(grep -E '^[[:space:]]*/dev/block/zram0[[:space:]]' "$DEVICE_DIR/rootdir/etc/fstab.mt6893" || true)"
    if grep -Fq 'zram_backingdev_size' <<< "$zram_line"; then
        fail "ZRAM backing-store allocation requires explicit kernel writeback support"
    else
        pass "ZRAM fstab does not request an unsupported backing store"
    fi
else
    fail "Missing rootdir/etc/fstab.mt6893"
fi
if ! grep -Fq '<bool name="config_zramWriteback">false</bool>' "$DEVICE_DIR/rro_overlays/FrameworkResOverlayPlatform/res/values/config.xml"; then
    fail "ZRAM writeback must remain disabled until kernel support is verified"
else
    pass "ZRAM writeback is disabled for the current kernel configuration"
fi

if ! grep -Eq '^[[:space:]]*BOARD_AVB_KEY_PATH[[:space:]]*[:?+]?=' "$DEVICE_DIR/BoardConfig.mk"; then
    warn "BOARD_AVB_KEY_PATH is unset; platform build defaults top-level vbmeta to AOSP testkey_rsa4096.pem"
elif grep -Fq 'external/avb/test/data/testkey_rsa4096.pem' "$DEVICE_DIR/BoardConfig.mk"; then
    warn "Top-level vbmeta explicitly uses the AOSP testkey_rsa4096.pem; never ship this"
fi

if grep -Eq 'AddImage\(info, "(dtbo|vbmeta|vbmeta_system|vbmeta_vendor)\.img"' "$DEVICE_DIR/releasetools.py"; then
    warn "OTA releasetools writes boot-chain images unconditionally; partition assumptions need device proof"
fi
if command -v python3 >/dev/null 2>&1; then
    ota_release_audit=0
    ota_args=("$DEVICE_DIR/releasetools.py" "$DEVICE_DIR/rootdir/etc/fstab.mt6893")
    if [ "$RELEASE_MODE" = "1" ]; then
        ota_inputs_ready=1
        if [ -z "${AETHER_OTA_PARTITION_INVENTORY:-}" ]; then
            fail "AETHER_RELEASE=1 requires AETHER_OTA_PARTITION_INVENTORY"
            ota_inputs_ready=0
        fi
        if [ -z "${AETHER_FASTBOOT_EVIDENCE:-}" ]; then
            fail "AETHER_RELEASE=1 requires AETHER_FASTBOOT_EVIDENCE"
            ota_inputs_ready=0
        fi
        if [ -z "${AETHER_LPDUMP_EVIDENCE:-}" ]; then
            fail "AETHER_RELEASE=1 requires AETHER_LPDUMP_EVIDENCE"
            ota_inputs_ready=0
        fi
        if [ "$ota_inputs_ready" -eq 1 ]; then
            ota_args+=(
                --partition-inventory "$AETHER_OTA_PARTITION_INVENTORY"
                --board-config "$DEVICE_DIR/BoardConfig.mk"
                --device-config "$DEVICE_DIR/device.mk"
                --fastboot-evidence "$AETHER_FASTBOOT_EVIDENCE"
                --lpdump-evidence "$AETHER_LPDUMP_EVIDENCE"
                --release
            )
            ota_release_audit=1
        fi
    fi
    if python3 "$DEVICE_DIR/tools/aether-ota-partition-audit.py" "${ota_args[@]}"; then
        if [ "$ota_release_audit" -eq 1 ]; then
            pass "OTA image destinations match the supplied device partition inventory"
        else
            warn "OTA image destinations were parsed; exact handset partition inventory is still required"
        fi
    else
        fail "OTA partition destination audit failed"
    fi
else
    warn "python3 unavailable; OTA partition audit skipped"
fi

if [ "$RELEASE_MODE" = "1" ]; then
    artifact_inputs_ready=1
    if [ -z "${AETHER_TARGET_FILES_ZIP:-}" ]; then
        fail "AETHER_RELEASE=1 requires AETHER_TARGET_FILES_ZIP from a completed full Android product build"
        artifact_inputs_ready=0
    fi
    if [ -z "${AETHER_BUILD_LOG:-}" ]; then
        fail "AETHER_RELEASE=1 requires AETHER_BUILD_LOG from the full Android product build"
        artifact_inputs_ready=0
    fi
    if [ -z "${AETHER_DEVICE_VALIDATION_REPORT:-}" ]; then
        fail "AETHER_RELEASE=1 requires AETHER_DEVICE_VALIDATION_REPORT from physical Nord 2 testing"
        artifact_inputs_ready=0
    fi
    if [ "$artifact_inputs_ready" -eq 1 ]; then
        if python3 "$DEVICE_DIR/tools/aether-release-artifact-audit.py" \
            --target-files "$AETHER_TARGET_FILES_ZIP" \
            --build-log "$AETHER_BUILD_LOG" \
            --device-validation-report "$AETHER_DEVICE_VALIDATION_REPORT" --release; then
            pass "Full Android target-files and physical-device validation evidence passed"
        else
            fail "Full Android build and physical-device release evidence audit failed"
        fi
    fi
else
    warn "Full Android target-files and physical-device validation are not yet supplied"
fi

if grep -Fq 'VENDOR_SECURITY_PATCH := 2025-07-05' "$DEVICE_DIR/BoardConfig.mk"; then
    warn "Vendor SPL is pinned to 2025-07-05; verify blob/kernel security fixes before release"
fi

printf '\nPreflight result: %s error(s), %s warning(s).\n' "$ERRORS" "$WARNINGS"
if [ "$ERRORS" -ne 0 ]; then
    printf 'Do not start a build until the errors are resolved.\n'
    exit 1
fi
printf 'Static source checks passed. Warnings remain release blockers; this does not validate a build or device.\n'

#!/usr/bin/env bash
#
# Exercise the source preflight in an isolated, synthetic Android tree.
# SPDX-License-Identifier: Apache-2.0
#
set -euo pipefail

SOURCE_DEVICE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TMP_ROOT="$(mktemp -d)"
OUTSIDE_ROOT="$(mktemp -d)"
trap 'rm -rf "$TMP_ROOT" "$OUTSIDE_ROOT"' EXIT

TEST_DEVICE_DIR="$TMP_ROOT/device/oplus/op6893"
mkdir -p "$TEST_DEVICE_DIR" \
    "$TMP_ROOT/vendor/oplus/op6893" \
    "$TMP_ROOT/kernel/oplus/mt6893"
cp -a "$SOURCE_DEVICE_DIR/." "$TEST_DEVICE_DIR/"
: > "$TMP_ROOT/vendor/oplus/op6893/op6893-vendor.mk"
git -C "$TMP_ROOT/vendor/oplus/op6893" init -q
git -C "$TMP_ROOT/vendor/oplus/op6893" -c user.name=AETHER -c user.email=aether@example.invalid commit --allow-empty -qm "synthetic vendor checkout"
mkdir -p "$TMP_ROOT/vendor/oplus/op6893/proprietary/odm/etc/camera"
cat > "$TMP_ROOT/vendor/oplus/op6893/proprietary/odm/etc/camera/CameraHWConfiguration.config" <<'EOF'
[ProjectInfo]
    Project = 20827
sensorIdx[0] = 0x0766; IMX766; 0.91
sensorIdx[1] = 0xF615; IMX615; 0.91
sensorIdx[2] = 0xF355; IMX355; 0.91
sensorIdx[3] = 0xF2e0; GCO2M1B; 0.91
EOF
mkdir -p "$TMP_ROOT/vendor/oplus/op6893/proprietary/odm/etc/init"
printf '    chmod 0666 /data/vendor/camera_update/reservetuningbin0\n' > "$TMP_ROOT/vendor/oplus/op6893/proprietary/odm/etc/init/init.camera_update.rc"
: > "$TMP_ROOT/kernel/oplus/mt6893/Makefile"
cat > "$TMP_ROOT/kernel/oplus/mt6893/Makefile" <<'EOF'
VERSION = 4
PATCHLEVEL = 19
SUBLEVEL = 325
EOF
mkdir -p "$TMP_ROOT/kernel/oplus/mt6893/arch/arm64/configs"
cat > "$TMP_ROOT/kernel/oplus/mt6893/arch/arm64/configs/mt6893_defconfig" <<'EOF'
CONFIG_RANDOMIZE_BASE=y
CONFIG_PANIC_ON_OOPS=y
CONFIG_SECURITY=y
CONFIG_SECURITY_SELINUX=y
CONFIG_SECURITY_SELINUX_DEVELOP=y
CONFIG_ZRAM=y
EOF

python3 - "$TEST_DEVICE_DIR/evolution.dependencies" "$TMP_ROOT" <<'PY'
import json
import os
import sys

with open(sys.argv[1], encoding="utf-8") as source:
    entries = json.load(source)
for entry in entries:
    os.makedirs(os.path.join(sys.argv[2], entry["target_path"]), exist_ok=True)
PY

OUTPUT="$(TARGET_PRODUCT=aether_op6893 bash "$TEST_DEVICE_DIR/tools/aether-preflight.sh")"
printf '%s\n' "$OUTPUT"

assert_output_contains() {
    local expected="$1"
    if [[ "$OUTPUT" != *"$expected"* ]]; then
        echo "Missing preflight output: $expected" >&2
        printf '%s\\n' "$OUTPUT" >&2
        exit 1
    fi
}


assert_output_contains "Camera sensor/tuning provenance audit completed; on-device compatibility remains a release evidence gate"
assert_output_contains "Active camera sensors: gc02m1b, imx355, imx615, imx766"
assert_output_contains "Every active camera sensor has both an ODM tuning blob and sensor-specific mode libraries"
assert_output_contains "AVB flags 3 disable verification and hashtree"
assert_output_contains "AOSP test AVB private key path is still configured"
assert_output_contains "BOARD_AVB_KEY_PATH is unset; platform build defaults top-level vbmeta to AOSP testkey_rsa4096.pem"
assert_output_contains "OTA generation is deliberately disabled"
assert_output_contains "vendor checkout must be pinned to bd964ff80aa2f3848276d44b9e87ac63ed3c66ce"
assert_output_contains "DN2101 A.20 extraction provenance file is missing"
assert_output_contains "proprietary-files.txt declares common blob source DN2101_11_A.01_250711, not target DN2101_11_A.20"
assert_output_contains "Vendor SPL is pinned to 2025-07-05"
assert_output_contains "SELinux development config is paired with enforcing=1 in BOARD_KERNEL_CMDLINE"

# The source preflight must fail closed if the enforcing argument is removed.
cp "$TEST_DEVICE_DIR/BoardConfig.mk" "$TEST_DEVICE_DIR/BoardConfig.with_enforcing.mk"
sed -i 's/ enforcing=1$//' "$TEST_DEVICE_DIR/BoardConfig.mk"
if TARGET_PRODUCT=aether_op6893 bash "$TEST_DEVICE_DIR/tools/aether-preflight.sh" >"$TMP_ROOT/missing_enforcing.log" 2>&1; then
    echo "Preflight accepted SELINUX_DEVELOP without enforcing=1" >&2
    exit 1
fi
grep -Fq "BOARD_KERNEL_CMDLINE must pass enforcing=1" "$TMP_ROOT/missing_enforcing.log"
mv "$TEST_DEVICE_DIR/BoardConfig.with_enforcing.mk" "$TEST_DEVICE_DIR/BoardConfig.mk"
assert_output_contains "Kernel hardening was inspected; exact CVE, vendor-module and firmware evidence remains required"
assert_output_contains "No Google hotword enrollment components or permission grants are copied"
assert_output_contains "No Google-specific SELinux domain or hotword permission residue remains"
grep -Fq 'AETHER_KERNEL_SOURCE_REVISION :=' "$TEST_DEVICE_DIR/BoardConfig.mk"
grep -Fq 'kernel_args+=(--expected-kernel-commit "$kernel_revision")' "$TEST_DEVICE_DIR/tools/aether-preflight.sh"
grep -Fq '"$DEVICE_DIR/BoardConfig.mk"' "$TEST_DEVICE_DIR/tools/aether-preflight.sh"
if [[ "$(grep -c 'camera_args+=(--runtime-test-report' "$TEST_DEVICE_DIR/tools/aether-preflight.sh")" -ne 1 ]]; then
    echo "Camera release preflight must pass exactly one runtime report" >&2
    exit 1
fi

# A unified release preflight must fail closed without exact device/kernel evidence.
RELEASE_OUTPUT="$(TARGET_PRODUCT=aether_op6893 AETHER_RELEASE=1 AETHER_AVB_RELEASE=1 bash "$TEST_DEVICE_DIR/tools/aether-preflight.sh" 2>&1 || true)"
for expected in \
    "AETHER_RELEASE=1 requires AETHER_CAMERA_COMPATIBILITY_EVIDENCE" \
    "AETHER_RELEASE=1 requires AETHER_CAMERA_RUNTIME_REPORT" \
    "AETHER_RELEASE=1 requires AETHER_KERNEL_SECURITY_EVIDENCE" \
    "AETHER_RELEASE=1 requires AETHER_KERNEL_CONFIG from the completed kernel build" \
    "AETHER_RELEASE=1 requires AETHER_CVE_INVENTORY" \
    "AETHER_RELEASE=1 requires AETHER_VENDOR_MODULE_MANIFEST" \
    "AETHER_RELEASE=1 requires AETHER_FIRMWARE_MANIFEST" \
    "AETHER_RELEASE=1 requires AETHER_SELINUX_POLICY_MANIFEST" \
    "AETHER_RELEASE=1 requires AETHER_VINTF_REPORT" \
    "AETHER_RELEASE=1 requires AETHER_TARGET_FILES_ZIP from a completed full Android product build" \
    "AETHER_RELEASE=1 requires AETHER_BUILD_LOG from the full Android product build" \
    "AETHER_RELEASE=1 requires AETHER_DEVICE_VALIDATION_REPORT from physical Nord 2 testing" \
    "AETHER_RELEASE=1 requires AETHER_OTA_PARTITION_INVENTORY" \
    "AETHER_RELEASE=1 requires AETHER_FASTBOOT_EVIDENCE" \
    "AETHER_RELEASE=1 requires AETHER_LPDUMP_EVIDENCE"; do
    if [[ "$RELEASE_OUTPUT" != *"$expected"* ]]; then
        echo "Missing release-gate message: $expected" >&2
        printf '%s\\n' "$RELEASE_OUTPUT" >&2
        exit 1
    fi
done
if [[ "$RELEASE_OUTPUT" == *"Kernel and firmware evidence passed release audit"* ]] || \
   [[ "$RELEASE_OUTPUT" == *"OTA image destinations match the supplied device partition inventory"* ]] || \
   [[ "$RELEASE_OUTPUT" == *"Full Android target-files and physical-device validation evidence passed"* ]]; then
    echo "Release preflight emitted a success message without device evidence" >&2
    printf '%s\\n' "$RELEASE_OUTPUT" >&2
    exit 1
fi


# Launcher3 must expose exactly three AETHER home-grid choices.
python3 - "$TEST_DEVICE_DIR/rro_overlays/Launcher3DeviceOverlay/res/xml/device_profiles.xml" <<'PY'
import sys
import xml.etree.ElementTree as ET
root = ET.parse(sys.argv[1]).getroot()
ns = {"l": "http://schemas.android.com/apk/res-auto"}
grids = root.findall("grid-option")
assert len(grids) == 3, f"expected 3 AETHER grids, found {len(grids)}"
expected = {
    "aether_simple": ("AETHER Simple", "5", "4", "aether_simple.db", "@xml/default_workspace_4x5", "true"),
    "aether_balanced": ("AETHER Balanced", "5", "5", "aether_balanced.db", "@xml/default_workspace_5x5", "false"),
    "aether_dense": ("AETHER Dense", "6", "5", "aether_dense.db", "@xml/default_workspace_5x6", "false"),
}
for grid in grids:
    name = grid.get("{http://schemas.android.com/apk/res-auto}name")
    title, rows, columns, db, layout, can_default = expected.pop(name)
    get = lambda key: grid.get("{http://schemas.android.com/apk/res-auto}" + key)
    assert get("title") == title
    assert get("numRows") == rows and get("numColumns") == columns
    assert get("numHotseatIcons") == "4"
    assert get("dbFile") == db and get("defaultLayoutId") == layout
    display = grid.find("display-option")
    assert display is not None and display.get("{http://schemas.android.com/apk/res-auto}canBeDefault") == can_default
assert not expected, f"missing AETHER grids: {sorted(expected)}"
PY
grep -Fq 'Launcher3DeviceOverlay' "$TEST_DEVICE_DIR/device.mk"

# The platform overlay must not disable SQLite durability guarantees.
python3 - "$TEST_DEVICE_DIR/rro_overlays/FrameworkResOverlayPlatform/res/values/config.xml" <<'PY'
import sys
import xml.etree.ElementTree as ET
root = ET.parse(sys.argv[1]).getroot()
values = {item.get("name"): (item.text or "").strip() for item in root}
expected = {
    "db_default_journal_mode": "DELETE",
    "db_default_sync_mode": "FULL",
    "db_wal_sync_mode": "NORMAL",
}
for name, value in expected.items():
    assert values.get(name) == value, f"{name}: expected {value}, got {values.get(name)}"
mask = values.get("config_icon_mask", "")
assert mask.startswith("M 50 0 C") and "L 100 75" in mask and "L 0 25" in mask, "AETHER squircle adaptive-icon mask missing or malformed"
PY
grep -Fq "Platform su integration is explicitly disabled" <<< "$OUTPUT"
grep -Fq "userdata F2FS fsync policy is POSIX" <<< "$OUTPUT"
grep -Fq "ZRAM writeback is disabled for the current kernel configuration" <<< "$OUTPUT"
grep -Fq "Vendor camera-update init exposes 1 world-writable tuning files" <<< "$OUTPUT"

# F2FS nobarrier mode must fail the preflight.
cp "$TEST_DEVICE_DIR/rootdir/etc/fstab.mt6893" "$TMP_ROOT/fstab.mt6893.good"
sed -i 's/fsync_mode=posix/fsync_mode=nobarrier/' "$TEST_DEVICE_DIR/rootdir/etc/fstab.mt6893"
if TARGET_PRODUCT=aether_op6893 bash "$TEST_DEVICE_DIR/tools/aether-preflight.sh" >/dev/null 2>&1; then
    echo "Preflight unexpectedly accepted F2FS nobarrier mode" >&2
    exit 1
fi
mv "$TMP_ROOT/fstab.mt6893.good" "$TEST_DEVICE_DIR/rootdir/etc/fstab.mt6893"

# Unsupported ZRAM backing-store allocation must fail the preflight.
cp "$TEST_DEVICE_DIR/rootdir/etc/fstab.mt6893" "$TMP_ROOT/fstab.mt6893.zram-good"
sed -i 's/zramsize=40%,max_comp_streams=8/zramsize=40%,max_comp_streams=8,zram_backingdev_size=512M/' "$TEST_DEVICE_DIR/rootdir/etc/fstab.mt6893"
if TARGET_PRODUCT=aether_op6893 bash "$TEST_DEVICE_DIR/tools/aether-preflight.sh" >/dev/null 2>&1; then
    echo "Preflight unexpectedly accepted unsupported ZRAM backing-store allocation" >&2
    exit 1
fi
mv "$TMP_ROOT/fstab.mt6893.zram-good" "$TEST_DEVICE_DIR/rootdir/etc/fstab.mt6893"


# An active sensor without a matching tuning library must fail preflight.
cp "$TMP_ROOT/vendor/oplus/op6893/proprietary/odm/etc/camera/CameraHWConfiguration.config" "$TMP_ROOT/camera-config.good"
printf 'sensorIdx[4] = 0x9999; IMX999; 0.91\n' >> "$TMP_ROOT/vendor/oplus/op6893/proprietary/odm/etc/camera/CameraHWConfiguration.config"
if python3 "$TEST_DEVICE_DIR/tools/aether-camera-provenance-audit.py" \
    "$TEST_DEVICE_DIR/proprietary-files.txt" \
    --camera-config "$TMP_ROOT/vendor/oplus/op6893/proprietary/odm/etc/camera/CameraHWConfiguration.config" \
    --release > "$TMP_ROOT/bad-camera-audit.txt" 2>&1; then
    echo "Camera release audit unexpectedly accepted an active sensor without tuning" >&2
    exit 1
fi
grep -Fq "active camera sensors lack matching ODM tuning blobs: imx999" "$TMP_ROOT/bad-camera-audit.txt"
mv "$TMP_ROOT/camera-config.good" "$TMP_ROOT/vendor/oplus/op6893/proprietary/odm/etc/camera/CameraHWConfiguration.config"

# Unreviewed world-writable paths in extracted vendor init must fail preflight.
cp "$TMP_ROOT/vendor/oplus/op6893/proprietary/odm/etc/init/init.camera_update.rc" "$TMP_ROOT/camera-init.good"
printf '    chmod 0666 /dev/aether_unreviewed\n' >> "$TMP_ROOT/vendor/oplus/op6893/proprietary/odm/etc/init/init.camera_update.rc"
if TARGET_PRODUCT=aether_op6893 bash "$TEST_DEVICE_DIR/tools/aether-preflight.sh" >/dev/null 2>&1; then
    echo "Preflight unexpectedly accepted an unreviewed vendor world-writable path" >&2
    exit 1
fi
mv "$TMP_ROOT/camera-init.good" "$TMP_ROOT/vendor/oplus/op6893/proprietary/odm/etc/init/init.camera_update.rc"

# AETHER must fail closed if the platform su integration is enabled.
cp "$TEST_DEVICE_DIR/aether_op6893.mk" "$TMP_ROOT/aether.mk.su"
sed -i 's/WITH_SU := false/WITH_SU := true/' "$TEST_DEVICE_DIR/aether_op6893.mk"
if TARGET_PRODUCT=aether_op6893 bash "$TEST_DEVICE_DIR/tools/aether-preflight.sh" >/dev/null 2>&1; then
    echo "Preflight unexpectedly accepted WITH_SU := true" >&2
    exit 1
fi
mv "$TMP_ROOT/aether.mk.su" "$TEST_DEVICE_DIR/aether_op6893.mk"

# Persistent ADB/root/debuggable settings must fail the security preflight.
cp "$TEST_DEVICE_DIR/configs/props/system.prop" "$TMP_ROOT/system.prop.secure"
printf '\nro.debuggable=1\n' >> "$TEST_DEVICE_DIR/configs/props/system.prop"
if TARGET_PRODUCT=aether_op6893 bash "$TEST_DEVICE_DIR/tools/aether-preflight.sh" >/dev/null 2>&1; then
    echo "Preflight unexpectedly accepted a debuggable system property" >&2
    exit 1
fi
mv "$TMP_ROOT/system.prop.secure" "$TEST_DEVICE_DIR/configs/props/system.prop"

cp "$TEST_DEVICE_DIR/configs/props/system.prop" "$TMP_ROOT/system.prop.root"
printf '\nro.adb.secure=0\n' >> "$TEST_DEVICE_DIR/configs/props/system.prop"
if TARGET_PRODUCT=aether_op6893 bash "$TEST_DEVICE_DIR/tools/aether-preflight.sh" >/dev/null 2>&1; then
    echo "Preflight unexpectedly accepted insecure ADB authentication" >&2
    exit 1
fi
mv "$TMP_ROOT/system.prop.root" "$TEST_DEVICE_DIR/configs/props/system.prop"

# Explicit permissive SELinux configuration must fail the preflight.
cp "$TEST_DEVICE_DIR/BoardConfig.mk" "$TMP_ROOT/BoardConfig.mk.selinux-good"
printf '\nBOARD_KERNEL_CMDLINE += androidboot.selinux=permissive\n' >> "$TEST_DEVICE_DIR/BoardConfig.mk"
if TARGET_PRODUCT=aether_op6893 bash "$TEST_DEVICE_DIR/tools/aether-preflight.sh" >/dev/null 2>&1; then
    echo "Preflight unexpectedly accepted permissive SELinux boot configuration" >&2
    exit 1
fi
mv "$TMP_ROOT/BoardConfig.mk.selinux-good" "$TEST_DEVICE_DIR/BoardConfig.mk"

# Malformed VINTF XML must fail preflight.
cp "$TEST_DEVICE_DIR/configs/vintf/manifest.xml" "$TMP_ROOT/vintf-manifest.good"
printf '%s\n' '<manifest' > "$TEST_DEVICE_DIR/configs/vintf/manifest.xml"
if TARGET_PRODUCT=aether_op6893 bash "$TEST_DEVICE_DIR/tools/aether-preflight.sh" >/dev/null 2>&1; then
    echo "Preflight unexpectedly accepted malformed VINTF XML" >&2
    exit 1
fi
mv "$TMP_ROOT/vintf-manifest.good" "$TEST_DEVICE_DIR/configs/vintf/manifest.xml"

# A syntactically valid manifest with the wrong VINTF type must fail.
cp "$TEST_DEVICE_DIR/configs/vintf/manifest.xml" "$TMP_ROOT/vintf-manifest.type-good"
sed -i 's/type="device"/type="framework"/' "$TEST_DEVICE_DIR/configs/vintf/manifest.xml"
if TARGET_PRODUCT=aether_op6893 bash "$TEST_DEVICE_DIR/tools/aether-preflight.sh" >/dev/null 2>&1; then
    echo "Preflight unexpectedly accepted a VINTF manifest with the wrong type" >&2
    exit 1
fi
mv "$TMP_ROOT/vintf-manifest.type-good" "$TEST_DEVICE_DIR/configs/vintf/manifest.xml"

if TARGET_PRODUCT=wrong_product bash "$TEST_DEVICE_DIR/tools/aether-preflight.sh" >/dev/null 2>&1; then
    echo "Preflight unexpectedly accepted an incorrect TARGET_PRODUCT" >&2
    exit 1
fi

# Missing synced dependency directory must fail.
rm -rf "$TMP_ROOT/kernel/oplus/mt6893"
if TARGET_PRODUCT=aether_op6893 bash "$TEST_DEVICE_DIR/tools/aether-preflight.sh" >/dev/null 2>&1; then
    echo "Preflight unexpectedly accepted a missing kernel dependency" >&2
    exit 1
fi
mkdir -p "$TMP_ROOT/kernel/oplus/mt6893"
: > "$TMP_ROOT/kernel/oplus/mt6893/Makefile"

# Duplicate target paths in the manifest must fail.
cp "$TEST_DEVICE_DIR/evolution.dependencies" "$TMP_ROOT/evolution.dependencies.good"
python3 - "$TEST_DEVICE_DIR/evolution.dependencies" <<'PY'
import json
import sys
path = sys.argv[1]
with open(path, encoding="utf-8") as source:
    data = json.load(source)
data.append(dict(data[0]))
with open(path, "w", encoding="utf-8") as target:
    json.dump(data, target)
PY
if TARGET_PRODUCT=aether_op6893 bash "$TEST_DEVICE_DIR/tools/aether-preflight.sh" >/dev/null 2>&1; then
    echo "Preflight unexpectedly accepted duplicate dependency targets" >&2
    exit 1
fi
mv "$TMP_ROOT/evolution.dependencies.good" "$TEST_DEVICE_DIR/evolution.dependencies"

# A non-string remote must fail schema validation.
cp "$TEST_DEVICE_DIR/evolution.dependencies" "$TMP_ROOT/evolution.dependencies.valid"
python3 - "$TEST_DEVICE_DIR/evolution.dependencies" <<'PY'
import json
import sys
path = sys.argv[1]
with open(path, encoding="utf-8") as source:
    data = json.load(source)
data[2]["remote"] = 17
with open(path, "w", encoding="utf-8") as target:
    json.dump(data, target)
PY
if TARGET_PRODUCT=aether_op6893 bash "$TEST_DEVICE_DIR/tools/aether-preflight.sh" >/dev/null 2>&1; then
    echo "Preflight unexpectedly accepted a non-string remote" >&2
    exit 1
fi
mv "$TMP_ROOT/evolution.dependencies.valid" "$TEST_DEVICE_DIR/evolution.dependencies"

# Path traversal in a dependency target must be rejected.
cp "$TEST_DEVICE_DIR/evolution.dependencies" "$TMP_ROOT/evolution.dependencies.path-valid"
python3 - "$TEST_DEVICE_DIR/evolution.dependencies" <<'PY'
import json
import sys
path = sys.argv[1]
with open(path, encoding="utf-8") as source:
    data = json.load(source)
data[0]["target_path"] = "../outside"
with open(path, "w", encoding="utf-8") as target:
    json.dump(data, target)
PY
if TARGET_PRODUCT=aether_op6893 bash "$TEST_DEVICE_DIR/tools/aether-preflight.sh" >/dev/null 2>&1; then
    echo "Preflight unexpectedly accepted a path-traversal target" >&2
    exit 1
fi
mv "$TMP_ROOT/evolution.dependencies.path-valid" "$TEST_DEVICE_DIR/evolution.dependencies"

# The current directory is not a valid dependency target.
cp "$TEST_DEVICE_DIR/evolution.dependencies" "$TMP_ROOT/evolution.dependencies.dot-valid"
python3 - "$TEST_DEVICE_DIR/evolution.dependencies" <<'PY'
import json
import sys
path = sys.argv[1]
with open(path, encoding="utf-8") as source:
    data = json.load(source)
data.append({
    "repository": "example/dot",
    "branch": "main",
    "target_path": ".",
})
with open(path, "w", encoding="utf-8") as target:
    json.dump(data, target)
PY
if TARGET_PRODUCT=aether_op6893 bash "$TEST_DEVICE_DIR/tools/aether-preflight.sh" >/dev/null 2>&1; then
    echo "Preflight unexpectedly accepted the current directory as a dependency target" >&2
    exit 1
fi
mv "$TMP_ROOT/evolution.dependencies.dot-valid" "$TEST_DEVICE_DIR/evolution.dependencies"

# Absolute and non-normalized dependency paths must be rejected.
for BAD_TARGET in "/tmp/outside" "vendor\\\\oplus\\\\escape" "vendor/../outside"; do
    cp "$TEST_DEVICE_DIR/evolution.dependencies" "$TMP_ROOT/evolution.dependencies.path-good"
    BAD_TARGET="$BAD_TARGET" python3 - "$TEST_DEVICE_DIR/evolution.dependencies" <<'PY'
import json
import os
import sys
path = sys.argv[1]
with open(path, encoding="utf-8") as source:
    data = json.load(source)
data[0]["target_path"] = os.environ["BAD_TARGET"]
with open(path, "w", encoding="utf-8") as target:
    json.dump(data, target)
PY
    if TARGET_PRODUCT=aether_op6893 bash "$TEST_DEVICE_DIR/tools/aether-preflight.sh" >/dev/null 2>&1; then
        echo "Preflight unexpectedly accepted unsafe target: $BAD_TARGET" >&2
        exit 1
    fi
    mv "$TMP_ROOT/evolution.dependencies.path-good" "$TEST_DEVICE_DIR/evolution.dependencies"
done

# Empty optional remotes and missing required schema fields must be rejected.
for MUTATION in empty_remote missing_branch; do
    cp "$TEST_DEVICE_DIR/evolution.dependencies" "$TMP_ROOT/evolution.dependencies.schema-good"
    MUTATION="$MUTATION" python3 - "$TEST_DEVICE_DIR/evolution.dependencies" <<'PY'
import json
import os
import sys
path = sys.argv[1]
with open(path, encoding="utf-8") as source:
    data = json.load(source)
if os.environ["MUTATION"] == "empty_remote":
    data[2]["remote"] = " "
else:
    del data[0]["branch"]
with open(path, "w", encoding="utf-8") as target:
    json.dump(data, target)
PY
    if TARGET_PRODUCT=aether_op6893 bash "$TEST_DEVICE_DIR/tools/aether-preflight.sh" >/dev/null 2>&1; then
        echo "Preflight unexpectedly accepted invalid schema mutation: $MUTATION" >&2
        exit 1
    fi
    mv "$TMP_ROOT/evolution.dependencies.schema-good" "$TEST_DEVICE_DIR/evolution.dependencies"
done

# A dependency symlink must not escape the Android source root.
ln -s "$OUTSIDE_ROOT" "$TMP_ROOT/vendor/oplus/op6893/escape"
python3 - "$TEST_DEVICE_DIR/evolution.dependencies" <<'PY'
import json
import sys
path = sys.argv[1]
with open(path, encoding="utf-8") as source:
    data = json.load(source)
data.append({
    "repository": "example/escape",
    "branch": "main",
    "target_path": "vendor/oplus/op6893/escape",
})
with open(path, "w", encoding="utf-8") as target:
    json.dump(data, target)
PY
if TARGET_PRODUCT=aether_op6893 bash "$TEST_DEVICE_DIR/tools/aether-preflight.sh" >/dev/null 2>&1; then
    echo "Preflight unexpectedly accepted a dependency symlink escaping the source root" >&2
    exit 1
fi

# Non-object manifest entries must fail cleanly rather than crash validation.
printf '%s\n' '[null]' > "$TEST_DEVICE_DIR/evolution.dependencies"
if TARGET_PRODUCT=aether_op6893 bash "$TEST_DEVICE_DIR/tools/aether-preflight.sh" >/dev/null 2>&1; then
    echo "Preflight unexpectedly accepted a non-object dependency entry" >&2
    exit 1
fi

# Malformed JSON and a non-array manifest root must fail cleanly.
printf '%s\n' '{invalid json' > "$TEST_DEVICE_DIR/evolution.dependencies"
if TARGET_PRODUCT=aether_op6893 bash "$TEST_DEVICE_DIR/tools/aether-preflight.sh" >/dev/null 2>&1; then
    echo "Preflight unexpectedly accepted malformed JSON" >&2
    exit 1
fi
printf '%s\n' '{}' > "$TEST_DEVICE_DIR/evolution.dependencies"
if TARGET_PRODUCT=aether_op6893 bash "$TEST_DEVICE_DIR/tools/aether-preflight.sh" >/dev/null 2>&1; then
    echo "Preflight unexpectedly accepted a non-array manifest root" >&2
    exit 1
fi

# An empty dependency array must not pass validation.
printf '%s\n' '[]' > "$TEST_DEVICE_DIR/evolution.dependencies"
if TARGET_PRODUCT=aether_op6893 bash "$TEST_DEVICE_DIR/tools/aether-preflight.sh" >/dev/null 2>&1; then
    echo "Preflight unexpectedly accepted an empty dependency array" >&2
    exit 1
fi


# Device-specific display calibration and UDFPS geometry must remain coherent.
python3 - "$TEST_DEVICE_DIR/rro_overlays/FrameworkResOverlayPlatform/res/values/config.xml" <<'PY'
import sys
import xml.etree.ElementTree as ET
root = ET.parse(sys.argv[1]).getroot()

def values(tag, name):
    node = root.find(f"{tag}[@name='{name}']")
    assert node is not None, f"Missing {name}"
    return [float(item.text) for item in node.findall("item")]

lux = values("integer-array", "config_autoBrightnessLevels")
nits = values("array", "config_autoBrightnessDisplayValuesNits")
backlight = values("integer-array", "config_screenBrightnessBacklight")
panel_nits = values("array", "config_screenBrightnessNits")
udfps = values("integer-array", "config_udfps_sensor_props")
assert len(nits) == len(lux) + 1
assert all(a < b for a, b in zip(lux, lux[1:]))
assert all(a <= b for a, b in zip(nits, nits[1:]))
assert len(backlight) == len(panel_nits) == 2
assert all(a < b for a, b in zip(backlight, backlight[1:]))
assert all(a < b for a, b in zip(panel_nits, panel_nits[1:]))
assert len(udfps) == 3 and udfps[2] > 0
assert 0 <= udfps[0] < 1080 and 0 <= udfps[1] < 2400
PY


# Every shipped permission and runtime-overlay XML must remain well-formed.
python3 - "$TEST_DEVICE_DIR" <<'PY'
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
root = Path(sys.argv[1])
files = sorted(
    path
    for directory in (root / "configs/permissions", root / "rro_overlays")
    for path in directory.rglob("*.xml")
)
assert files, "No permission or overlay XML files found"
for path in files:
    ET.parse(path)
print(f"Parsed {len(files)} permission and overlay XML files.")
PY


# Userdata must retain F2FS POSIX fsync semantics and encryption.
python3 - "$TEST_DEVICE_DIR/rootdir/etc/fstab.mt6893" <<'PY'
import sys
from pathlib import Path
lines = Path(sys.argv[1]).read_text().splitlines()
userdata = next((line for line in lines if "/dev/block/by-name/userdata" in line), None)
assert userdata, "userdata fstab entry missing"
assert "fsync_mode=posix" in userdata
assert "fsync_mode=nobarrier" not in userdata
assert "fileencryption=aes-256-xts:aes-256-cts:v2+inlinecrypt" in userdata
assert "fsverity" in userdata
PY


# Do not advertise ZRAM writeback unless the MT6893 kernel enables it.
python3 - "$TEST_DEVICE_DIR" <<'PY'
import sys
from pathlib import Path
root = Path(sys.argv[1])
overlay = (root / "rro_overlays/FrameworkResOverlayPlatform/res/values/config.xml").read_text()
assert '<bool name="config_zramWriteback">false</bool>' in overlay
zram = next((line for line in (root / "rootdir/etc/fstab.mt6893").read_text().splitlines()
             if "/dev/block/zram0" in line), None)
assert zram and "zram_backingdev_size" not in zram
PY

# World-writable init interfaces must match the explicitly reviewed baseline.
python3 "$TEST_DEVICE_DIR/tools/aether-dac-audit.py" "$TEST_DEVICE_DIR/rootdir/etc/init.mt6893.rc"
python3 - "$TEST_DEVICE_DIR" "$TMP_ROOT" <<'PY'
import subprocess
import sys
from pathlib import Path
root, tmp = Path(sys.argv[1]), Path(sys.argv[2])
source = root / "rootdir/etc/init.mt6893.rc"
fixture = tmp / "init.mt6893.dac-negative.rc"
fixture.write_text(source.read_text() + "\n    chmod 0666 /dev/aether_unreviewed_test\n")
result = subprocess.run(
    [sys.executable, str(root / "tools/aether-dac-audit.py"), str(fixture)],
    capture_output=True, text=True,
)
assert result.returncode == 1, result.stdout + result.stderr
assert "/dev/aether_unreviewed_test" in result.stdout
PY

# Release mode must not proceed without all four externally managed AVB keys.
if AETHER_AVB_RELEASE=1 TARGET_PRODUCT=aether_op6893 bash "$TEST_DEVICE_DIR/tools/aether-preflight.sh" >/dev/null 2>&1; then
    echo "Preflight unexpectedly accepted release mode without AVB keys" >&2
    exit 1
fi
if AETHER_AVB_KEY_TOP=/tmp/aether-test-key TARGET_PRODUCT=aether_op6893 bash "$TEST_DEVICE_DIR/tools/aether-preflight.sh" >/dev/null 2>&1; then
    echo "Preflight unexpectedly accepted an incomplete AVB key set" >&2
    exit 1
fi

echo "Preflight positive, warning, and negative tests passed."

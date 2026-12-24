#!/usr/bin/env bash
#
# AETHER OS 27.3.1 — reproducible first target-files build
# SPDX-License-Identifier: Apache-2.0
#
# Run from the root of a fully synced Android source tree:
#   bash device/oplus/op6893/tools/aether-build.sh
#
# This builds target-files only. OTA generation is intentionally disabled.

set -euo pipefail

TOP="$(pwd -P)"
DEVICE_DIR="$TOP/device/oplus/op6893"
PRODUCT="aether_op6893"
VARIANT="${AETHER_BUILD_VARIANT:-userdebug}"

if [[ ! -f "$TOP/build/envsetup.sh" ]]; then
    echo "[BLOCKER] Run this script from the root of a complete Android source checkout." >&2
    exit 2
fi
if [[ ! -f "$DEVICE_DIR/aether_op6893.mk" ]]; then
    echo "[BLOCKER] AETHER device tree is not at device/oplus/op6893." >&2
    exit 2
fi
if [[ ! -d "$TOP/vendor/oplus/op6893" ]]; then
    echo "[BLOCKER] Pinned vendor_oplus_op6893 dependency is missing." >&2
    exit 2
fi
if [[ ! -d "$TOP/kernel/oplus/mt6893" ]]; then
    echo "[BLOCKER] Pinned MT6893 kernel dependency is missing." >&2
    exit 2
fi

python3 "$DEVICE_DIR/tools/aether-vendor-provenance-audit.py" \
    --vendor-dir "$TOP/vendor/oplus/op6893" --proprietary-files "$DEVICE_DIR/proprietary-files.txt"

TARGET_PRODUCT="$PRODUCT" bash "$DEVICE_DIR/tools/aether-preflight.sh"

command -v repo >/dev/null 2>&1 || { echo "[BLOCKER] repo launcher is required to record exact synced source revisions." >&2; exit 2; }
repo manifest -r -o "$TOP/aether-build-manifest.lock.xml"
sha256sum "$TOP/aether-build-manifest.lock.xml" | tee "$TOP/aether-build-manifest.lock.sha256"

# shellcheck disable=SC1091
source "$TOP/build/envsetup.sh"
lunch "${PRODUCT}-${VARIANT}"

echo "[BUILD] Building target-files package for ${PRODUCT}-${VARIANT}"
mka target-files-package

OUT="$TOP/out/target/product/op6893"
if [[ ! -d "$OUT" ]]; then
    echo "[BLOCKER] Expected product output directory is missing: $OUT" >&2
    exit 1
fi
shopt -s nullglob
packages=("$OUT"/*target_files*.zip)
if (( ${#packages[@]} == 0 )); then
    echo "[BLOCKER] target-files-package completed without a target-files ZIP in $OUT" >&2
    exit 1
fi
printf '[PASS] target-files package(s):\n'
printf '  %s\n' "${packages[@]}"
echo "[NOTICE] This is a build artifact, not proof of A.20 compatibility or bootability."
echo "[NOTICE] Do not flash. OTA packaging remains disabled pending device-derived partition and AVB evidence."

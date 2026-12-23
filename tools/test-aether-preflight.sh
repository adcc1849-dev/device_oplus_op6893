#!/usr/bin/env bash
#
# Exercise the source preflight in an isolated, synthetic Android tree.
# SPDX-License-Identifier: Apache-2.0
#
set -euo pipefail

SOURCE_DEVICE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TMP_ROOT="$(mktemp -d)"
trap 'rm -rf "$TMP_ROOT"' EXIT

TEST_DEVICE_DIR="$TMP_ROOT/device/oplus/op6893"
mkdir -p "$TEST_DEVICE_DIR" \
    "$TMP_ROOT/vendor/oplus/op6893" \
    "$TMP_ROOT/kernel/oplus/mt6893"
cp -a "$SOURCE_DEVICE_DIR/." "$TEST_DEVICE_DIR/"
: > "$TMP_ROOT/vendor/oplus/op6893/op6893-vendor.mk"
: > "$TMP_ROOT/kernel/oplus/mt6893/Makefile"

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
printf '%s\\n' "$OUTPUT"

grep -Fq "AVB flags 3 disable verification and hashtree" <<< "$OUTPUT"
grep -Fq "AOSP test AVB private key path is still configured" <<< "$OUTPUT"

if TARGET_PRODUCT=wrong_product bash "$TEST_DEVICE_DIR/tools/aether-preflight.sh" >/dev/null 2>&1; then
    echo "Preflight unexpectedly accepted an incorrect TARGET_PRODUCT" >&2
    exit 1
fi

rm "$TMP_ROOT/vendor/oplus/op6893/op6893-vendor.mk"
if TARGET_PRODUCT=aether_op6893 bash "$TEST_DEVICE_DIR/tools/aether-preflight.sh" >/dev/null 2>&1; then
    echo "Preflight unexpectedly accepted a missing vendor dependency" >&2
    exit 1
fi

echo "Preflight positive, warning, and negative tests passed."

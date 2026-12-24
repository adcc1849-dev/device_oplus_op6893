#!/usr/bin/env bash
# Read-only DN2101 A.20 vendor/ODM capture over ADB; no root and no device writes.
# Run from Termux on the helper phone while the Nord 2 is booted into Android.
set -euo pipefail
OUT="${1:-dn2101-a20-stock-capture}"
ADB="${ADB:-adb}"
mkdir -p "$OUT"
command -v "$ADB" >/dev/null 2>&1 || { echo "[BLOCKER] adb not found" >&2; exit 2; }
[[ "$("$ADB" get-state 2>/dev/null || true)" == "device" ]] || { "$ADB" devices -l; echo "[BLOCKER] Boot Android, enable USB debugging and authorize this helper." >&2; exit 2; }
getprop_value() { "$ADB" shell getprop "$1" 2>/dev/null | tr -d "\r"; }
MODEL="$(getprop_value ro.product.model)"
DEVICE="$(getprop_value ro.product.device)"
NAME="$(getprop_value ro.product.name)"
DISPLAY="$(getprop_value ro.build.display.id)"
FINGERPRINT="$(getprop_value ro.build.fingerprint)"
PROJECT="$(getprop_value ro.separate.soft)"
{ printf "ro.product.model=%s\n" "$MODEL"; printf "ro.product.device=%s\n" "$DEVICE"; printf "ro.product.name=%s\n" "$NAME"; printf "ro.build.display.id=%s\n" "$DISPLAY"; printf "ro.build.fingerprint=%s\n" "$FINGERPRINT"; printf "ro.separate.soft=%s\n" "$PROJECT"; } > "$OUT/device-properties.txt"
if [[ "$DEVICE" != "OP515BL1" || "$NAME" != "DN2101IND" || "$PROJECT" != "20827" || "$DISPLAY" != "DN2101_11_A.20" ]]; then echo "[BLOCKER] Device is not reporting the expected DN2101 India A.20 baseline." >&2; cat "$OUT/device-properties.txt" >&2; exit 1; fi
echo "[CAPTURE] Pulling /vendor, /odm and system VINTF. Several GB may be required."
for partition in vendor odm; do "$ADB" pull "/$partition" "$OUT/$partition" || { echo "[BLOCKER] Could not completely pull /$partition." >&2; exit 1; }; done
"$ADB" pull /system/etc/vintf "$OUT/system-vintf" >/dev/null
( cd "$OUT"; find vendor odm system-vintf -type f -print0 | sort -z | xargs -0 -r sha256sum > file-sha256.txt; sha256sum device-properties.txt file-sha256.txt > capture-manifest.sha256 )
echo "[PASS] Read-only A.20 vendor/ODM capture complete: $OUT"
echo "[NEXT] Zip this directory and attach it here for blob, fstab, init and VINTF comparison."

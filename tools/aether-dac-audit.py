#!/usr/bin/env python3
"""Guard reviewed MT6893 init permissions and highlight the vendor camera-update exception."""
import re
import sys
from pathlib import Path

BASELINE = {
    "/dev/exm0", "/dev/goodix_fp", "/dev/gps_emi", "/dev/kmsg",
    "/dev/mali0", "/dev/oplus_display", "/dev/pmem_multimedia", "/dev/uio0",
    "/proc/mtk_jpeg", "/sys/kernel/oplus_display/aod_area",
    "/sys/kernel/oplus_display/aod_light_mode_set", "/sys/kernel/oplus_display/dim_alpha",
    "/sys/kernel/oplus_display/dim_dc_alpha", "/sys/kernel/oplus_display/dimlayer_bl_en",
    "/sys/kernel/oplus_display/esd", "/sys/kernel/oplus_display/esd_status",
    "/sys/kernel/oplus_display/ffl_set", "/sys/kernel/oplus_display/hbm",
    "/sys/kernel/oplus_display/max_brightness", "/sys/kernel/oplus_display/mipi_hopping",
    "/sys/kernel/oplus_display/oplus_brightness", "/sys/kernel/oplus_display/oplus_max_brightness",
    "/sys/kernel/oplus_display/oplus_notify_fppress", "/sys/kernel/oplus_display/osc",
    "/sys/kernel/oplus_display/panel_pwr", "/sys/kernel/oplus_display/panel_serial_number",
    "/sys/kernel/oplus_display/seed",
}
CAMERA_UPDATE_RE = re.compile(r"^/data/vendor/camera_update/reservetuningbin\d+$")

def main() -> int:
    sources = [Path(value) for value in sys.argv[1:]] or [Path("rootdir/etc/init.mt6893.rc")]
    observed = set()
    for source in sources:
        if not source.is_file():
            print(f"ERROR: init file not found: {source}", file=sys.stderr)
            return 2
        for line in source.read_text(encoding="utf-8").splitlines():
            match = re.match(r"^\s*chmod\s+([0-7]{3,4})\s+(\S+)", line)
            if match and (int(match.group(1), 8) & 0o002):
                observed.add(match.group(2))

    camera_update = sorted(path for path in observed if CAMERA_UPDATE_RE.fullmatch(path))
    unexpected = sorted(observed - BASELINE - set(camera_update))
    missing = sorted(BASELINE - observed)
    if unexpected or missing:
        if unexpected:
            print("Unreviewed world-writable interface(s): " + ", ".join(unexpected))
        if missing:
            print("Baseline interface(s) no longer world-writable: " + ", ".join(missing))
        print("Review and update the baseline deliberately; do not bypass this check.")
        return 1

    reviewed = observed & BASELINE
    print(f"PASS: {len(reviewed)} world-writable MT6893 init interfaces match the existing audit baseline.")
    if camera_update:
        print(f"[HIGH-RISK REVIEW] Vendor camera-update init exposes {len(camera_update)} world-writable tuning files under /data/vendor/camera_update.")
        print("[INFO] The path pattern is recognized only to prevent a false-positive; its DAC and SELinux access model is not approved by this audit.")
    print("NOTE: baseline entries are not approved as secure; see AETHER_RELEASE_GATES.md.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())

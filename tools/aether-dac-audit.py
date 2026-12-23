#!/usr/bin/env python3
"""Guard the reviewed set of world-writable MT6893 init interfaces.

This is a change detector, not proof that the listed interfaces are safe.
Every baseline entry remains subject to the SELinux/DAC release review in
AETHER_RELEASE_GATES.md.
"""
import re
import sys
from pathlib import Path

BASELINE = {
    "/dev/exm0",
    "/dev/goodix_fp",
    "/dev/gps_emi",
    "/dev/kmsg",
    "/dev/mali0",
    "/dev/oplus_display",
    "/dev/pmem_multimedia",
    "/dev/uio0",
    "/proc/mtk_jpeg",
    "/sys/kernel/oplus_display/aod_area",
    "/sys/kernel/oplus_display/aod_light_mode_set",
    "/sys/kernel/oplus_display/dim_alpha",
    "/sys/kernel/oplus_display/dim_dc_alpha",
    "/sys/kernel/oplus_display/dimlayer_bl_en",
    "/sys/kernel/oplus_display/esd",
    "/sys/kernel/oplus_display/esd_status",
    "/sys/kernel/oplus_display/ffl_set",
    "/sys/kernel/oplus_display/hbm",
    "/sys/kernel/oplus_display/max_brightness",
    "/sys/kernel/oplus_display/mipi_hopping",
    "/sys/kernel/oplus_display/oplus_brightness",
    "/sys/kernel/oplus_display/oplus_max_brightness",
    "/sys/kernel/oplus_display/oplus_notify_fppress",
    "/sys/kernel/oplus_display/osc",
    "/sys/kernel/oplus_display/panel_pwr",
    "/sys/kernel/oplus_display/panel_serial_number",
    "/sys/kernel/oplus_display/seed",
}

def main() -> int:
    source = Path(sys.argv[1] if len(sys.argv) > 1 else
                  "rootdir/etc/init.mt6893.rc")
    if not source.is_file():
        print(f"ERROR: init file not found: {source}", file=sys.stderr)
        return 2
    observed = set()
    for number, line in enumerate(source.read_text(encoding="utf-8").splitlines(), 1):
        # Parse numeric chmod modes rather than matching only two spellings.
        # The old expression missed equivalent forms such as `chmod 666`.
        match = re.match(r"^\s*chmod\s+([0-7]{3,4})\s+(\S+)", line)
        if match and (int(match.group(1), 8) & 0o002):
            observed.add(match.group(2))
    added = sorted(observed - BASELINE)
    removed = sorted(BASELINE - observed)
    if added or removed:
        if added:
            print("Unreviewed world-writable interface(s): " + ", ".join(added))
        if removed:
            print("Baseline interface(s) no longer world-writable: " + ", ".join(removed))
        print("Review and update the baseline deliberately; do not bypass this check.")
        return 1
    print(f"PASS: {len(observed)} world-writable init interfaces match the reviewed audit baseline.")
    print("NOTE: baseline entries are not approved as secure; see AETHER_RELEASE_GATES.md.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())

# DN2101 A.20 vendor and partition compatibility status

## Pinned public source snapshot

The device tree currently selects `vendor_oplus_op6893` branch `bka` and the
MT6893 kernel branch `bka`. The public vendor branch currently resolves to:

- Vendor: `Evolution-X-Devices/vendor_oplus_op6893`
- Vendor branch: `bka`
- Vendor commit: `bd964ff80aa2f3848276d44b9e87ac63ed3c66ce`
- Kernel commit: `62ed02cb0e66ae38751898aa52dcfbffbc9cae84`

The vendor repository contains generated proprietary copy/build metadata and
blobs. Its generated `op6893-vendor.mk` does not identify a DN2101 A.20 stock
package, extraction date, or source firmware fingerprint. A branch name, SoC
match, or repository name is not proof of firmware provenance. The lock file
records the exact public snapshot but explicitly leaves A.20 compatibility
unverified.

## What is required to establish A.20 compatibility

The public vendor snapshot must be compared against the user's actual stock
A.20 firmware, not guessed from another MT6893 phone or a later Nord 2 build.
The evidence set must contain:

1. Exact stock OTA package SHA-256 and metadata confirming
   `DN2101_11_A.20`, project `20827`, and pre-device `OP515BL1`.
2. Extraction tool/version and the raw extraction manifest hash.
3. SHA-256 inventory of every extracted vendor/ODM blob.
4. Vendor and ODM build properties, VINTF manifests, init rc files, fstab,
   camera sensor configuration and firmware/module version identifiers.
5. A machine-readable comparison against the pinned vendor tree: required
   files, hashes, ELF architecture/needed libraries, VINTF HALs, init services,
   SELinux labels and active camera sensor tuning.
6. Runtime checks on the DN2101 A.20 baseline after a candidate boots.

Use `tools/aether-vendor-provenance-audit.py` to check the public vendor
checkout and a provenance report. Release mode fails closed without complete
device-derived evidence. The sample lock file is a status record, not proof.

## Partition compatibility

The existing BoardConfig sizes and logical partition group values are
unverified candidates. The fstab currently contains duplicate and competing
mount definitions. The OTA writer has been changed to fail closed rather than
write DTBO/vbmeta images blindly.

Capture fresh evidence from the actual DN2101 in **bootloader fastboot** and
from its super metadata. Save the complete outputs of:

- `fastboot getvar all`
- `fastboot getvar current-slot`
- `lpdump` for the active super metadata

The evidence must identify the fastboot product, unlocked/secure state,
userspace-fastboot state, slot topology, every direct partition and byte size,
all logical partitions, super block devices and sizes, and logical group
maximum sizes. Then run:

```sh
python3 tools/aether-capture-partition-inventory.py \
  --fastboot fastboot-getvar-all.txt \
  --lpdump lpdump.txt \
  --output dn2101-a20-partitions.json

python3 tools/aether-ota-partition-audit.py \
  --fstab rootdir/etc/fstab.mt6893 \
  --releasetools releasetools.py \
  --inventory dn2101-a20-partitions.json \
  --board-config BoardConfig.mk
```

Do not infer an A-only layout from missing fastboot output. The capture tool
requires an explicit current-slot response and the expected partitions. Its
output is not release-ready if any evidence is missing or inconsistent.
Do not flash or change the current A.20 firmware while collecting this
read-only evidence.

## Full Android build path

The repository is a device tree, not a complete Android source checkout.
A full build requires the exact platform manifest, all pinned dependencies,
vendor tree, kernel source, prebuilts, and a Linux build host with substantial
disk, RAM and build time. GitHub source-check Actions only compile selected
Java/resources and run static validators; they do not build Android images.
A full Android source build cannot honestly be claimed from those checks.

Before the first full build, freeze the platform manifest branch/commit and
every dependency revision, run repo sync, verify proprietary file presence,
run the device preflight, then build `aether_op6893` and generate target-files.
The build must be followed by AOSP `checkvintf`, image/AVB inspection and
partition-size comparison against the fresh inventory. Device boot testing
remains a separate acceptance gate.

## Current decision

**Not A.20 vendor-compatible yet; partition map not yet established; not
build/release ready.** The vendor commit is now pinned as an auditable source
snapshot, but its extraction provenance is unknown. The partition auditor
cannot produce a truthful device inventory without actual DN2101 evidence.


## Newly confirmed vendor-source mismatch

The first line of the device tree's `proprietary-files.txt` states:
`Unpinned common blobs from DN2101_11_A.01_250711`. The target firmware is
DN2101_11_A.20. This is direct repository evidence that at least the listed
unpinned common blob set is sourced from A.01 rather than the required A.20
baseline. It does not prove every A.01 blob fails on A.20, but it means the
current blob manifest cannot be accepted as an exact A.20 extraction.

The vendor provenance audit now parses that header and reports the mismatch.
Do not silence the blocker by editing the header. Resolve it by comparing the
actual A.20 vendor/ODM files and replacing/re-pinning only blobs whose hashes,
interfaces and runtime behavior are verified.

A read-only capture helper is available at
`tools/aether-capture-stock-vendor.sh`. Run it from Termux on the CMF helper
phone while the Nord 2 is booted normally, USB debugging is enabled and the
helper is authorized:

```sh
bash device/oplus/op6893/tools/aether-capture-stock-vendor.sh dn2101-a20-stock-capture
```

It verifies the live device reports DN2101 India A.20, pulls `/vendor`,
`/odm` and system VINTF files, and hashes the capture. It is read-only and
does not require root. The resulting directory can be zipped and supplied for
the detailed comparison.

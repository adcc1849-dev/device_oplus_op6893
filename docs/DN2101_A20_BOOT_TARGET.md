# DN2101 A.20 boot target — AETHER OS 27.3.1

## Required baseline

This target is for the India OnePlus Nord 2 5G (DN2101), device family OP515BL1,
MT6893 / oplus6893, currently running OxygenOS 11 A.20 (Android 11) with an
unlocked bootloader.

The build and installation plan must not assume:
- a PC or Linux build host is available to the device owner;
- a custom recovery is installed;
- root or Magisk is installed;
- a different Nord 2 regional variant or Realme X7 Max partition map;
- that the unlocked bootloader accepts AETHER's AVB keys in locked state.

## Compatibility strategy

1. Treat A.20 as the initial firmware/vendor baseline until fresh device evidence
   proves that the owner has changed firmware.
2. Preserve the existing bootloader, preloader, LK/LK2, modem, TEE and other
   device firmware partitions. Do not include firmware flashing in an initial
   ROM installation package.
3. Use only proprietary vendor blobs extracted from, or independently proven
   compatible with, the DN2101 A.20 firmware. A similarly named MT6893 device
   or a different Nord 2 firmware release is not sufficient proof.
4. Validate the actual DN2101 vendor manifest, framework compatibility matrix,
   HAL service instances and runtime service availability before claiming
   vendor compatibility.
5. Capture the real partition inventory from bootloader fastboot and super
   metadata before finalizing image sizes, dynamic partition groups, fstab,
   releasetools destinations or OTA behavior.
6. Keep the bootloader unlocked during engineering and testing. Never instruct
   the owner to relock it as part of installation or recovery.
7. The owner must not need to buy a PC or install root/Magisk as a prerequisite.
   This is an installation constraint, not permission to skip image validation.
   Build infrastructure must be arranged on the development side; a phone-only
   installation path can be designed only after verified images and recovery
   procedures exist.
8. Do not flash until a complete build exists, all target images pass static
   and signature checks, the exact partition map is validated, and a tested
   recovery route to the known-good A.20 firmware is available.

## Source-level blockers identified

The current tree is not yet an A.20-ready flash target. The following are
specific unresolved items; they must be resolved with device-derived evidence,
not by guessing:

- `evolution.dependencies` selects the `bka` branches for both
  `vendor_oplus_op6893` and `kernel_oplus_mt6893`. The branch names alone do
  not establish that the proprietary blobs and kernel configuration match the
  DN2101 A.20 firmware. Record exact upstream commit IDs, extraction firmware
  build IDs, and blob provenance before accepting either dependency.
- `rootdir/etc/fstab.mt6893` contains repeated mount points with competing
  ext4/erofs entries for dynamic partitions, repeated boot/recovery entries,
  and repeated nvdata/nvcfg entries. Do not select or delete entries until the
  actual A.20 fstab, filesystem formats, first-stage mount behavior, and
  Android 16 init/fs_mgr expectations have been compared.
- `BoardConfig.mk` contains candidate boot/recovery/dtbo and super sizes plus
  a candidate logical group size. These are not validated by the user's A.20
  device inventory. The current AVB configuration also uses AOSP test keys and
  has no production top-level signing key. It is engineering-only.
- `releasetools.py` currently writes dtbo, vbmeta, vbmeta_system, and
  vbmeta_vendor unconditionally to by-name destinations. Those writes must not
  be shipped until the exact DN2101 partition inventory, image provenance,
  AVB chain, and intended update semantics have been proven. Initial install
  must preserve stock firmware partitions.
- The current device manifest and framework matrices are static source inputs,
  not a substitute for the actual A.20 vendor/ODM manifests and AOSP
  `checkvintf` against the built target-files package.

Until these are resolved, the correct status is **not flashable**. A static
source-check pass does not waive any of these blockers.

## Boot acceptance gates

A bootable candidate is not accepted merely because source checks pass. It must:
- build the complete target and produce target-files plus flashable images;
- pass AOSP VINTF checks against the actual device/vendor manifests;
- use the correct DN2101 kernel, DTB/DTBO and ramdisk/init configuration;
- mount system, vendor, product, system_ext, metadata and userdata correctly;
- pass AVB verification in the intended unlocked-bootloader mode;
- reach Android framework setup without a boot loop or fatal init/HAL crash;
- pass runtime tests for display/touch, telephony, data, Wi-Fi, Bluetooth,
  audio, cameras, fingerprint, NFC, GNSS, sensors, charging and suspend/resume.

## Current evidence status

The repository contains static source audits and synthetic regression fixtures.
These do not establish that A.20 vendor blobs are compatible, that the
partition map matches this device, that a complete Android image builds, or
that AETHER boots. Those gates remain open until real device evidence exists.

No test-key AVB configuration, guessed partition size, or cross-device blob
mapping is a release solution.

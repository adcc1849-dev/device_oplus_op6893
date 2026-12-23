# AETHER OS 27.3.1 — Engineering and Release Gates

This document records the minimum evidence required before producing or installing a public AETHER build for the OnePlus Nord 2 5G (DN2101 / denniz).

## Current engineering state

- Product target: `aether_op6893`.
- Shared device tree: `oplus6893`; AETHER OTA assertions are restricted to `denniz,OP515BL1`.
- Google Mobile Services: disabled at the AETHER product configuration level with `WITH_GMS := false`.
- Device tree: inherited from the Evolution X / LineageOS platform base; this fork is not yet an independently validated ROM.
- No successful AETHER build, boot test, hardware test, or OTA test is recorded.
- No AETHER image is approved for installation.

## Hard release blockers

### 1. AVB signing and verified boot

The inherited device configuration currently uses the AOSP test RSA key for recovery, `vbmeta_system`, and `vbmeta_vendor`, and sets AVB flags to `3`, disabling both hashtree and verification. It also leaves `BOARD_AVB_KEY_PATH` undefined. In the exact LineageOS `android_build` `lineage-23.2` build-system source, an undefined `BOARD_AVB_KEY_PATH` falls back to `external/avb/test/data/testkey_rsa4096.pem` for the top-level `vbmeta.img`. Therefore, the root vbmeta is also test-signed even though that fallback is not written in this device tree. This is not an acceptable public-release configuration. The current DN2101 baseline is bootloader-unlocked, but no verified evidence establishes that its bootloader can enroll or trust an AETHER AVB public key. The AVB static audit's regression suite now exercises actual blocker enforcement for unsupported/missing algorithms, duplicate rollback-index locations, and flags that disable verification; this validates the policy checker, not the bootloader trust chain. An unlocked bootloader accepting an engineering image is not proof of a valid locked-state trust chain. AETHER development therefore keeps the bootloader unlocked; relocking is explicitly out of scope.

Before release:
- Generate AETHER release keys in a trusted environment.
- Define and validate the top-level `BOARD_AVB_KEY_PATH` and `BOARD_AVB_ALGORITHM`; do not rely on the platform's implicit test-key fallback.
- Require an explicit supported signing algorithm for every configured top-level, recovery, `vbmeta_system`, and `vbmeta_vendor` AVB key; a key path without a matching algorithm is not accepted by the static release audit.
- Define separate, intentional keys/algorithms for recovery, `vbmeta_system`, and `vbmeta_vendor` as required by the device's actual AVB chain. Confirm which keys are trusted by the bootloader and which are delegated through chained vbmeta descriptors.
- Keep all private keys outside this repository and outside public CI artifacts.
- Audit the complete AVB chain, chained vbmeta images, rollback-index locations, recovery signing, and bootloader expectations.
- Validate signing and boot on a test device while the bootloader remains unlocked.
- Do not relock the bootloader as part of development or first-install testing.

Do not simply delete the AVB flags or replace key paths without validating the complete chain. An inconsistent AVB configuration can make the device unbootable. The Android APK signing certificate (for example `PRODUCT_DEFAULT_DEV_CERTIFICATE`) is a separate trust domain from AVB image-signing keys; changing one does not secure the other.

### 2. Google Mobile Services exclusion

The AETHER product sets `WITH_GMS := false` before inheriting the Evolution/Lineage common product configuration. The inspected common product makefiles gate their GMS package-set inheritance on `WITH_GMS == true`; the device tree itself also does not intentionally add a GMS package set.
The device configuration also no longer copies Google hotword-enrollment permission grants or the associated common-util library permission declaration; the source preflight and CI guard against reintroducing those references.

This is a source-level configuration check, not proof that the final image contains no Google service or privileged package. Before release:
- Inspect the resolved product package list and generated target-files package manifest for GMS packages, Google privileged apps, setup components, and unintended Google services.
- Inspect installed APK/APEX contents and init/service definitions in the built images.
- Keep generic Android platform components and codec configuration files distinct from GMS; a Google-named codec XML file alone is not a GMS service.
- Record the audit output for the exact build revision.

The inherited Evolution common makefile may still set the informational `ro.com.google.clientidbase` property when no client ID is supplied. That property alone does not install or enable GMS; do not treat it as proof of GMS presence or absence.

### 3. Firmware compatibility and VINTF target level

The device manifest currently declares `target-level="6"`. AOSP maps FCM 6 to Android 12; Android 16 supports FCM levels 6, 7, 8, 202404, and 202504. FCM 6 is therefore still within Android 16's supported compatibility window, but that fact alone does not prove this Nord 2 vendor image satisfies FCM 6. The device tree also declares `PRODUCT_SHIPPING_API_LEVEL := 30` (Android 11), while the user's current stock baseline is OxygenOS A.20 / Android 11. The target-level declaration may reflect a later vendor firmware lineage; that provenance has not been established.

The exact firmware baseline required by the Android 16 device build has not been established against the Nord 2's current OxygenOS A.20 / Android 11 baseline. Do not raise or lower `target-level` based on the Android framework version alone.

Before release:
- Identify the exact firmware from which the vendor and ODM blobs were extracted.
- Verify that its vendor manifest, vendor API level, HAL implementations, and kernel/vendor interface support the declared FCM 6 target.
- Run the platform's VINTF compatibility checks against the resolved Android 16 framework matrices and the actual vendor/ODM images.
- Keep the current target-level unchanged until that compatibility evidence exists.


The camera evidence validator now rejects evidence reviewed more than 180 days ago or dated in the future. Cross-project camera-library compatibility references must use HTTPS. CI regression fixtures exercise valid evidence, stale evidence and insecure cross-project references. This verifies evidence-validation behavior only; it does not establish that the DN2101 camera HAL or any imported tuning blob works on physical hardware.

Before release:
- Obtain the firmware requirement from the active device maintainer or authoritative installation documentation.
- Identify the exact required firmware package and verify its device variant and integrity.
- Document a safe firmware migration path.
- Do not assume A.20 firmware is compatible, and do not flash firmware based on an unverified third-party claim.

### 4. Partition map and recovery

The device tree describes dynamic partitions and a recovery-based, non-A/B OTA model. The exact live partition map and every partition target used by the custom releasetools script still require confirmation on the target device.

Before release:
- Capture and review the target device's partition metadata and fastboot variables.
- Confirm the existence and semantics of `dtbo`, `vbmeta`, `vbmeta_system`, and `vbmeta_vendor` on the exact DN2101 variant.
- Review the unconditional image writes in `releasetools.py`; do not treat the current OTA package as safe until each destination and source-image assumption is proven.
- Validate recovery boot, sideload, data format/encryption behavior, and a complete restore path.
- Keep `AB_OTA_UPDATER := false` unless the device's slot and Virtual A/B support are independently proven.

### 5. Kernel security

The inherited MT6893 kernel reports Linux 4.19.325. The upstream 4.19 stable series is end-of-life; downstream commits alone do not prove complete security maintenance.

Before release:
- Audit the downstream kernel patch history against relevant Android and Linux CVEs.
- Record the kernel source revision and the security fixes actually present.
- Establish a maintainable vendor-kernel backport process or evaluate a realistic newer-kernel port.
- Never advertise current kernel security support based only on the Android vendor security patch property.

#### CVE inventory evidence contract

The kernel release audit now parses the CVE inventory instead of accepting a matching SHA-256 as sufficient evidence. The JSON file must use `schema_version: 1`, identify the exact pinned kernel commit, carry an ISO review date no more than 180 days old, and contain a non-empty `entries` array. Each entry must have a unique CVE identifier, a component (`kernel`, `vendor_module`, or `firmware`), a disposition (`fixed` or `not_affected` for release), a substantive assessment, and an HTTPS advisory/source reference. `affected` and `under_investigation` dispositions block release. A kernel `fixed` entry must provide a full fix commit that is an ancestor of the pinned kernel HEAD. Vendor-module and firmware fixes still require source-backed references and matching manifests; the audit does not infer their implementation from the kernel Git history.

CI regression tests cover malformed or stale inventories, duplicate CVEs, unresolved dispositions, weak assessments, and a mismatched kernel revision. Passing these tests validates the evidence format and consistency rules only; it does not perform a vulnerability scan or prove that the inventory is complete. A qualified reviewer must enumerate applicable Android, Linux, MediaTek and vendor-module advisories for the exact shipped source and firmware.

### 6. Proprietary dependency provenance

The camera proprietary dependency and its source availability/provenance remain unverified. All proprietary blobs must be extracted from a matching, legally usable firmware source and checked for correct device variant and API compatibility.

The shared `proprietary-files.txt` retains camera tuning/mode-library entries annotated as sourced from RMX3031 firmware. The synced vendor camera configuration independently identifies the handset project as 20827 and lists active sensors IMX766, IMX615, IMX355 and GCO2M1B; matching tuning and mode-library filenames are present for those sensors under the 20817 tuning family. Additional 20615-family sensor libraries (hi846, imx471, imx682, ov02b10) are not referenced by that active sensorIdx list and remain candidates for unused shared blobs. The static mapping is now automated, but the actual DN2101 physical sensor/module IDs, extraction firmware provenance, runtime HAL selection and each blob's consumer still require handset/vendor validation. Do not blindly prune the extra libraries or assume the camera is fully functional from filename mapping alone.

## VINTF validation evidence

The source preflight now checks that the device manifest is well-formed XML with `type="device"` and a numeric target level, and that both device-specific framework compatibility matrix fragments are well-formed `type="framework"` matrices without an FCM `level` attribute. These checks catch malformed source metadata only. They do not replace `assemble_vintf`, target-files VINTF compatibility validation, or runtime VTS testing.

AOSP references:
- [VINTF compatibility matrices](https://source.android.com/docs/core/architecture/vintf/comp-matrices): defines device/framework matrix roles and the device-specific framework matrix conventions.
- [FCM lifecycle](https://source.android.com/docs/core/architecture/vintf/fcm): maps FCM 6 to Android 12 and lists Android 16's supported FCM versions.
- [VINTF match rules](https://source.android.com/docs/core/architecture/vintf/match-rules): requires the device manifest target FCM level to match the corresponding framework matrix level.

### 7. ZRAM writeback capability
- The MT6893 kernel `mt6893_defconfig` currently enables `CONFIG_ZRAM=y` but does not enable `CONFIG_ZRAM_WRITEBACK`; the kernel's ZRAM Kconfig defaults writeback to disabled.
- The platform overlay therefore disables `config_zramWriteback`, and the ZRAM fstab entry does not reserve a backing-store allocation. Do not re-enable writeback unless the shipped kernel config and runtime sysfs interface both prove support.
- Source reference: `Evolution-X-Devices/kernel_oplus_mt6893`, branch `bka`, files `arch/arm64/configs/mt6893_defconfig` and `drivers/block/zram/Kconfig`.

### 8. Userdata F2FS flush semantics
- The userdata mount uses `fsync_mode=posix` rather than `nobarrier`. F2FS documents `nobarrier` as suppressing cache-flush commands for non-atomic files; retain POSIX semantics unless the UFS device's power-loss behavior and cache-flush guarantees are independently validated.
- This change is intended to improve durability under unexpected power loss without switching to the substantially heavier `strict` mode. It still requires device-level performance, suspend/resume, and power-cut testing before release.
- Reference: Linux F2FS mount-option documentation, https://www.kernel.org/doc/html/v5.7/filesystems/f2fs.html

### 9. World-writable device and sysfs interfaces
- `tools/aether-dac-audit.py` pins the currently observed world-writable init interface set and fails CI if a new path is added or an existing path changes without review. This is a regression detector only; it does not certify the baseline as safe or replace SELinux/DAC consumer analysis.
- `rootdir/etc/init.mt6893.rc` contains world-writable DAC modes for hardware interfaces including `/dev/goodix_fp`, `/dev/oplus_display`, `/dev/uio0`, `/dev/exm0`, `/dev/gps_emi`, `/dev/pmem_multimedia`, `/dev/kmsg`, and multiple `/sys/kernel/oplus_display/*` controls.
- These modes are not proof of an exploitable path by themselves: SELinux labels and domain permissions may still deny access. They are nevertheless a release-review item because broad DAC permissions increase the impact of any SELinux policy mistake.
- Before release, map each node to its actual HAL/service consumer, inspect its file context and allow rules, then reduce DAC access to the minimum compatible owner/group/mode. Do not blanket-change modes before verifying vendor HAL operation, fingerprint, display, camera/media, GPS, and charger paths.
- Device validation must include negative access tests from untrusted app domains and positive operation tests from the intended HAL domains.

## Required build validation

Run from a correctly initialized Android build environment after all manifest dependencies are synced:

1. Confirm the product is discovered: `lunch aether_op6893-userdebug`.
2. Run product configuration and Soong/Kati generation without errors.
3. Build boot, recovery, vendor boot (if applicable), vbmeta images, target-files, and OTA package.
4. Inspect the generated target-files metadata, partition list, AVB descriptors, signing certificates, OTA assertions, and update-script operations.
5. Rebuild from a clean checkout to check reproducibility and undeclared local dependencies.

A successful compile is necessary but is not evidence of device bootability or hardware correctness.

## Required device validation

Do not call a build stable until these functions have been tested on the exact DN2101 hardware:

- First boot, reboot, shutdown, recovery, and bootloader transitions.
- SIM, voice calls, SMS, mobile data, VoLTE/IMS where supported.
- Wi-Fi, hotspot, Bluetooth, NFC, GPS, and USB data/OTG.
- Rear and front cameras, autofocus, OIS, flash, video, and camera switching.
- Fingerprint, face unlock if implemented, sensors, vibration, audio, microphones, and speakers.
- Charging, battery reporting, thermal behavior, suspend, idle drain, and performance under sustained load.
- File-based encryption, lockscreen credential changes, SELinux enforcing, app permissions, and per-app network controls.
- AVB state, verified boot behavior, recovery sideload, full OTA, incremental OTA, and rollback/recovery procedures.

## Installation policy

- No experimental image is to be flashed to the user's daily-driver Nord 2 until the firmware, partition map, recovery path, and build artifacts have been independently checked.
- Never relock the bootloader during initial AETHER testing.
- Never perform BROM/preloader writes or other low-level MediaTek operations as a routine installation step.
- If any prerequisite is unknown, stop before writing partitions and resolve the uncertainty first.

## Status vocabulary

- **Audited**: source/configuration inspected; no runtime claim implied.
- **Build-verified**: exact revision compiles successfully in a recorded environment.
- **Boot-verified**: exact image boots on the exact DN2101 variant.
- **Hardware-verified**: named hardware function passed a documented test.
- **Release-verified**: signing, AVB, recovery, OTA, rollback, and installation documentation all passed end-to-end validation.

Do not promote a status without recorded evidence.


## AVB implementation references

The AVB fallback finding above was checked against the exact platform branch used by this device tree's LineageOS 23.2 dependency:

- [LineageOS android_build — core/Makefile, lineage-23.2](https://github.com/LineageOS/android_build/blob/lineage-23.2/core/Makefile): when `BOARD_AVB_ENABLE := true` and `BOARD_AVB_KEY_PATH` is unset, the build sets `BOARD_AVB_ALGORITHM := SHA256_RSA4096` and `BOARD_AVB_KEY_PATH := external/avb/test/data/testkey_rsa4096.pem`. The same file requires a dedicated recovery key when non-A/B recovery images are built.
- [LineageOS android_build — core/board_config.mk, lineage-23.2](https://github.com/LineageOS/android_build/blob/lineage-23.2/core/board_config.mk): confirms the device AVB key variables are consumed as board configuration variables.
- [LineageOS android_external_avb — README, lineage-23.2](https://github.com/LineageOS/android_external_avb/blob/lineage-23.2/README.md): documents vbmeta descriptors, chained partitions, rollback protection, and AVB's trust model.

These references explain build-system behavior; they do not establish which AVB public key the Nord 2 bootloader trusts. That must be established from device-specific bootloader/firmware evidence before changing the root key or attempting locked-state verification.

## AVB release-key custody preflight

The repository intentionally contains no AETHER private signing keys. Before an authorized release build, the release operator must provide offline-managed key files through a protected build environment and map each key to the exact AVB descriptor/partition role established by inspection of the built image chain. A key filename or successful RSA parse does not establish that the Nord 2 bootloader trusts that key.

The release-key preflight must fail closed unless all configured key paths exist, are regular files, are outside the source checkout, are not group/world-readable, and pass private-key integrity checks. It must never print key material or copy keys into the source tree or CI artifacts. The final trust-chain decision remains blocked until the device's bootloader trust anchor and chained vbmeta descriptors are independently established. Do not substitute generated test keys or switch AVB flags to make an image boot.

### 10. MT6893 kernel security evidence snapshot (2026-12-23)

The inspected dependency is `Evolution-X-Devices/kernel_oplus_mt6893`, branch `bka`. Its kernel `Makefile` identifies Linux `4.19.325`. CI now checks the actual pinned upstream source revision `62ed02cb0e66ae38751898aa52dcfbffbc9cae84` and its `mt6893_defconfig` against the device hardening audit; this is a source/defconfig audit, not a compiled kernel or hardware test. `BoardConfig.mk` records that revision as `AETHER_KERNEL_SOURCE_REVISION`; release preflight compares the checked-out kernel HEAD against this pin, so a moving `bka` branch cannot silently change the kernel used for a release. The latest 100 commits returned by the repository API span 2026-01-31 through 2026-05-25. The newest inspected commit was `62ed02cb0e66ae38751898aa52dcfbffbc9cae84` (NL80211 WPA3 enumeration), not a kernel security-fix commit. The sample does contain upstream-labelled fixes, including `8b04b4cb94c62d24961277bfde721904c43fcbf4` (file-descriptor table alignment) and `ced476c876d30bde65e7434f46d064e4b70658bc` (BPF stack-map overflow check on 32-bit architectures). These demonstrate that some upstream changes are being integrated; commit subjects alone do not establish CVE applicability, completeness, or the state of the remaining kernel and vendor modules.

The inspected `mt6893_defconfig` explicitly enables `CONFIG_RANDOMIZE_BASE=y`, `CONFIG_ZRAM=y`, `CONFIG_SECURITY_SELINUX_DEVELOP=y`, and `CONFIG_PANIC_ON_OOPS=y`. The selected ZRAM Kconfig does not establish writeback support; the current defconfig does not enable `CONFIG_ZRAM_WRITEBACK`. The presence of `CONFIG_SECURITY_SELINUX_DEVELOP` is a review item: verify the final user build's SELinux mode, boot parameters, policy and runtime enforcement; do not infer enforcing status from this config symbol alone.

The device tree currently advertises `VENDOR_SECURITY_PATCH := 2025-07-05`. That property is metadata, not a CVE inventory and not proof that the kernel or proprietary vendor modules contain fixes through that date. Before release, produce a machine-readable comparison of the exact kernel commit, vendor module revisions and applicable Android/Linux CVEs, and validate the built image's SELinux state. Until then, classify kernel security as **unverified**; do not describe the kernel as current or fully patched. The release evidence JSON must also record `selinux_enforcing: true` and the SHA-256 of the final compiled SELinux policy as `selinux_policy_sha256`; the audit rejects missing or false enforcement evidence. It also requires SHA-256 digests for the CVE applicability review (`cve_inventory_sha256`) and the extracted firmware manifest (`firmware_manifest_sha256`), in addition to the vendor kernel-module manifest digest. This is a release evidence requirement, not a substitute for runtime testing on the Nord 2. Release audit now hashes the actual files supplied through `--cve-inventory`, `--vendor-module-manifest`, `--firmware-manifest`, `--selinux-policy-manifest` and `--vintf-report` and compares each digest with the evidence JSON; a free-form hash string without its matching source file is rejected. The generated kernel `.config` is also hash-bound, and the kernel source checkout must match the recorded Git commit and be clean.
### 11. Camera blob provenance gate (2026-12-23)

The device's vendor tree contains CameraHWConfiguration.config with Project = 20827, matching the Nord 2 product project. The proprietary manifest also contains sensor-specific tuning and camera-mode libraries whose filenames carry sensor tuning-family tags such as 20615 and 20817. Those filename tags are not the handset project ID and must not be conflated with it. The earlier RMX3031 source annotation for the 20615 tuning family still requires provenance review. The repository now contains tools/aether-camera-provenance-audit.py; it distinguishes the device Project field from per-sensor tuning tags, checks that each active CameraHWConfiguration sensor has both an ODM tuning blob and sensor-specific camera-mode libraries, and release mode fails closed unless the extracted camera configuration confirms project 20827, every active sensor has matching tuning and mode libraries, and a device-specific compatibility evidence JSON plus a separate runtime test report match the exact camera config, proprietary manifest and report hashes. Unified release preflight requires `AETHER_CAMERA_COMPATIBILITY_EVIDENCE` and `AETHER_CAMERA_RUNTIME_REPORT`. Synthetic/placeholder build fingerprints or compatibility references are rejected by default; the CI-only `--allow-synthetic-evidence` override is never passed by device release preflight. That evidence must identify physical sensor IDs, document any cross-project tuning compatibility reference, identify the tested AETHER build, and include a passed runtime camera test matrix plus a hashed test report. The CI fixture is synthetic and is not evidence of Nord 2 camera functionality.

Before a camera release can pass, obtain a clean DN2101/20827 vendor extraction and record for every camera sensor: physical sensor/module ID, kernel driver/module, camera-provider/HAL metadata, tuning library and checksum, firmware dependency, and supported modes. Validate all rear/front cameras, autofocus, OIS/EIS, flash, HDR, portrait, night, video frame rates and camera switching on the actual handset. Do not delete or replace the existing RMX3031-labelled blobs based on filename alone.

### 12. Filesystem and partition-layout cautions

The device fstab declares system, vendor, product, odm and system_ext as logical partitions, while recovery, boot, vbmeta and dtbo are direct by-name partitions. AB_OTA_UPDATER := false remains deliberate. The fstab also includes avb=vbmeta_system for system and avb for vendor/product/system_ext; these descriptors must be checked against the built vbmeta images and the actual Nord 2 partition table. Source XML/fstab parsing is not a substitute for lpdump, avbtool info_image, fastboot getvar all, and a verified recovery/sideload test. No OTA or recovery image is approved for installation until those checks agree. The repository now includes tools/aether-capture-partition-inventory.py, which combines a saved fastboot getvar all capture with lpdump output, records only partition/bootloader metadata (not the device serial), hashes both evidence files, and emits a schema-versioned JSON inventory. Release-mode OTA audit accepts only this verified JSON format and checks the required direct and logical partitions; a hand-written partition-name list is no longer sufficient. It also requires the original fastboot/lpdump capture files and re-parses them to verify their SHA-256 digests, partition names, logical metadata and sizes. The four current releasetools writes are explicitly mapped and tested: dtbo.img→dtbo, vbmeta.img→vbmeta, vbmeta_system.img→vbmeta_system and vbmeta_vendor.img→vbmeta_vendor; unexpected, duplicate or misdirected image writes fail release audit. The auditor also enforces the reviewed `AppendExtra` call topology and scans literal payloads, rejecting extra or variable-based direct image/block writes outside the single approved `AddImage` template so they cannot bypass the four-image allowlist. The schema-v2 inventory also captures the maximum size of the `main` logical partition group from lpdump. The OTA audit re-parses and hashes that field against the raw capture, then compares it with `BOARD_MAIN_SIZE`; the capture and release auditors also reject a main-group maximum larger than the physical super device; this closes the previous gap where the dynamic partition group capacity was not independently checked. The inventory also verifies A-only topology: no active current-slot and no slot-suffixed direct partitions, matching the explicit AB_OTA_UPDATER := false device configuration. A/B metadata is rejected rather than silently treated as non-A/B. Boot, recovery, dtbo, userdata, main-group and super sizes must match BoardConfig.mk exactly; the super size is independently parsed from lpdump and cross-checked against fastboot when fastboot reports it, while all required direct partitions must report positive sizes; conflicting duplicate size records are rejected. Obtaining lpdump output from the exact Nord 2 without introducing an unverified recovery path remains outstanding.
### 13. Vendor camera-update DAC/SELinux review

Inspection of the synced vendor_oplus_op6893 bka tree found init.camera_update.rc creating /data/vendor/camera_update with mode 0777 and owner camera:camera, then creating 70 reservetuningbin files and applying chmod 0666. The device tree's existing DAC baseline only covered rootdir/etc/init.mt6893.rc, so this vendor init surface was previously outside that audit. The DAC audit now recognizes this exact reservetuningbinN pattern as a high-risk review item while still rejecting any other unreviewed world-writable path; preflight checks the extracted vendor init file when present.

Do not simply change these permissions: the camera HAL's update flow and SELinux labels/rules have not yet been traced. Before release, identify every process that reads/writes these files, the applicable file_contexts type and allow rules, whether updates are authenticated/integrity-checked, and whether the directory can be narrowed to a dedicated group or service. The audit's pattern recognition is not a security approval.
Camera sensor cross-check against the synced vendor tree: CameraHWConfiguration.config identifies project 20827 and lists the active sensorIdx set as IMX766, IMX615, IMX355 and GCO2M1B (normalized to gc02m1b). The proprietary manifest contains matching ODM tuning libraries for all four under the 20817 tuning family. This is stronger evidence than filename-only project-ID comparison and the automated audit now checks the active sensorIdx set against the ODM tuning filenames. The manifest also contains additional 20615-family ODM tuning libraries for hi846, imx471, imx682 and ov02b10 that are not referenced by the active sensorIdx set; treat these as possible unused shared blobs, not as active Nord 2 camera sensors, and do not remove them until runtime dependency tracing confirms they are unused.
### 14. AETHER visual foundation

The FrameworkResOverlayPlatform overrides Android's adaptive-icon mask with an AETHER rounded-squircle path. Launcher3DeviceOverlay now defines three selectable grid presets—AETHER Simple (4×5), AETHER Balanced (5×5) and AETHER Dense (5×6)—with a four-icon dock and Simple as the first-boot default. These are real resource overlays consumed by the existing Trebuchet/Launcher3 grid system, and isolated tests validate the profile XML and default-selection flags. They do not constitute a custom launcher implementation: custom Control Centre, lock-screen redesign, app-switcher redesign, notifications redesign and the broader Liquid Glass interface remain unimplemented.

### 15. AETHER Home launcher foundation

A product-specific `AetherLauncher` Android application is registered in the AETHER product package list as a HOME candidate. Its exported HOME/DEFAULT activity enumerates launcher activities through PackageManager, sorts app labels, displays app icons in a responsive 4- or 5-column grid, supports live text filtering by app label or package name, dismisses the keyboard on the search IME action, launches selected apps, and persists three user-selectable density presets (Simple, Balanced, Dense). The measured grid width responds to safe-area/display-cutout insets and reflows when the content width changes; category chips and primary settings actions use at least 48dp touch targets. It includes a live clock, translucent rounded search/dock surfaces with subtle elevation, a four-slot favorites dock whose entries are pinned/unpinned and reordered left/right by long-pressing app tiles, with order persisted locally, and an app-library category strip driven only by Android's declared `ApplicationInfo` category metadata, including an `Other` filter for uncategorized apps. Category selection persists locally. Long-press menus also expose Android's App info screen for each app. A dedicated Home Settings activity controls clock visibility, app labels, translucent surfaces and grid density, and provides a shortcut to Android's default Home app selector; reset preserves dock favorites while clearing appearance and category preferences. Its adaptive launcher icon has foreground/background layers and an Android 13+ monochrome layer for themed icons. These are early glass-inspired surfaces, not true backdrop blur or a completed Liquid Glass implementation. AETHER's Framework resource overlay also sets `config_supportsMultiWindow=false` and `config_supportsSplitScreenMultiWindow=false`, and the product does not advertise Android freeform-window support; this encodes the requested single-window interaction policy at the framework resource layer. The effective overlay must still be confirmed in a full product build. It declares narrowly scoped launcher-intent package visibility rather than the broad `QUERY_ALL_PACKAGES` permission, requests no `INTERNET` permission, uses the platform signing certificate, and applies edge-to-edge system-bar/display-cutout insets.

`Launcher3QuickStep` may also remain installed as the system recents/Quickstep provider, so Android can present a first-run HOME-app chooser. The product does not yet provision the AetherLauncher HOME role automatically. This is an initial functional HOME shell, not the finished AETHER launcher. It does not yet implement persistent workspace placement, folders, widgets, dock reordering or per-layout favorites, gesture navigation integration, app library categories, icon packs, full adaptive color themes, true system-level backdrop blur/material integration, animation tuning, backup/restore, accessibility review, or launcher-specific performance and memory profiling. The app has passed AAPT2 resource compilation/linking and `javac` compilation against the Android SDK in CI, plus source-level manifest/resource/integration checks. This is not a Soong product build; the app has not yet been packaged by the actual Android build graph, installed, or exercised on the Nord 2. Do not describe the launcher as production-ready until those checks are complete.

### 16. AVB release-key custody tooling

`tools/aether-avb-key-custody.py` validates the four configured AVB signing roles (top-level vbmeta, recovery, vbmeta_system and vbmeta_vendor) without printing, copying or modifying private key material. It requires regular, non-symlink, non-hard-linked key files outside the source checkout, owned by the build user, with 0400/0600 permissions inside a build-user-owned directory that is not group/world-writable. It rejects reuse of the same private key file across roles, parses RSA private keys, and enforces the currently configured key sizes (RSA-4096 for top-level vbmeta; RSA-2048 for the three subordinate roles). CI generates disposable test keys outside the checkout to exercise success, permission/directory rejection, duplicate-key rejection and in-tree-key rejection.

The checker runs during normal preflight only when one or more key paths are supplied; otherwise preflight reports that release keys are not configured. Release mode is selected with `AETHER_AVB_RELEASE=1` and fails closed unless all four absolute key paths are supplied through `AETHER_AVB_KEY_TOP`, `AETHER_AVB_KEY_RECOVERY`, `AETHER_AVB_KEY_VBMETA_SYSTEM` and `AETHER_AVB_KEY_VBMETA_VENDOR`. Each supplied path must resolve to the same file configured by the corresponding `BOARD_AVB_*_KEY_PATH` in BoardConfig.mk, and the configured algorithms must match the required RSA sizes. Release mode also runs the static AVB audit with fail-closed semantics, so flags 3, test keys, an unset top-level key, or missing explicit numeric rollback indexes/locations for the root, recovery and chained vbmeta roles remain blockers. Passing these checks proves only local file custody, key integrity and source-to-environment mapping; it does not prove the public keys are trusted by the Nord 2 bootloader, that AVB descriptors/chained vbmeta are correctly constructed, or that the image boots. The existing AVB flags-3 and AOSP test-key configuration remain release blockers until the complete trust chain is established.

### 17. Recovery and OTA destination audit

`tools/aether-ota-partition-audit.py` parses the literal image writes in `releasetools.py` and cross-references the destinations against the device fstab's by-name declarations and AVB references. The current OTA code unconditionally writes `dtbo`, `vbmeta`, `vbmeta_system` and `vbmeta_vendor` in both full and incremental OTA flows. The audit now requires the exact image-to-partition mapping (`dtbo.img`→`dtbo`, `vbmeta.img`→`vbmeta`, `vbmeta_system.img`→`vbmeta_system`, `vbmeta_vendor.img`→`vbmeta_vendor`) and rejects duplicate, missing or unexpected image writes. The fstab directly declares `dtbo`, `vbmeta` and `vbmeta_vendor`; `vbmeta_system` appears as an AVB chain reference rather than a direct mount entry.

The audit intentionally does not treat fstab as proof of physical partition existence. `tools/aether-capture-partition-inventory.py` now creates a privacy-minimized JSON inventory from saved `fastboot getvar all` and `lpdump` output, recording evidence hashes without retaining the handset serial. The OTA audit's `--release` mode accepts only this verified JSON schema, requires the DN2101 codename/product, unlocked and secure bootloader state, an explicit no-A/B current-slot result consistent with `AB_OTA_UPDATER := false` in device.mk, complete direct/logical partition lists, positive sizes for all four OTA image targets, the `main` logical-group maximum size, valid source-evidence hashes and a capture no older than 30 days. Release audit also re-hashes and reparses the original fastboot/lpdump evidence files, compares the reconstructed partition lists and sizes, and cross-checks boot/recovery/dtbo/userdata, the `main` logical-group size and the super block-device size against BoardConfig, and verifies the captured current-slot state against `AB_OTA_UPDATER` in device.mk. `AETHER_RELEASE=1` therefore requires `AETHER_OTA_PARTITION_INVENTORY`, `AETHER_FASTBOOT_EVIDENCE` and `AETHER_LPDUMP_EVIDENCE`. It fails if any OTA destination is absent or any evidence differs. CI uses synthetic inventories only to test the parser; those fixtures are not Nord 2 partition evidence. Before any release OTA, obtain the exact DN2101 partition inventory (including the four destinations), verify partition sizes and boot-chain semantics against the device, inspect generated target-files and AVB descriptors, and test recovery/sideload/rollback on a controlled device. The existing OTA updater remains unapproved.

### 18. Hermes client integration boundary

`HERMES_INTEGRATION.md` defines the intended trust boundary for the CMF-hosted Hermes instance: Hermes remains on the CMF Phone 1, while AETHER on the Nord 2 is an unprivileged client. It specifies authenticated pairing, TLS validation, Keystore-backed credential storage, explicit action confirmations, offline behavior and a required protocol-adapter contract. The running Hermes instance's actual API/version/authentication/streaming schema has not been inspected, so no endpoint or port is assumed and no client is shipped yet. This workstream remains design-only until the host contract is verified and end-to-end security tests pass.

### 19. Kernel and firmware evidence audit

`tools/aether-kernel-firmware-audit.py` now checks the MT6893 defconfig for KASLR, panic-on-oops, kernel security framework, SELinux and ZRAM prerequisites; reports SELinux development-mode and ZRAM-writeback review flags; reads the kernel version and vendor SPL metadata; and requires a machine-readable evidence record for the exact kernel commit, CVE review date, vendor-module manifest digest, firmware build/variant, VINTF validation, SELinux enforcing-state evidence and a SHA-256 digest of the final SELinux policy. Release mode fails closed on missing or mismatched evidence, verifies that the recorded kernel commit exactly matches `git rev-parse HEAD`, rejects dirty or untracked files in the checked-out kernel source, and hashes the generated build `.config` against the reviewed security evidence. Defconfig-only review is insufficient for release. CI exercises the schema using synthetic inputs; those fixtures are not evidence about the Nord 2.

The current dependency remains Linux 4.19.325. The audit marks the upstream-EOL 4.19 series as a release review blocker even if the evidence fields are populated. The actual kernel CVE inventory, vendor module coverage, exact firmware provenance, full VINTF compatibility and built-image SELinux enforcement remain unverified. This tool does not automatically backport kernel fixes or certify runtime SELinux enforcement.

### 20. Unified release preflight

The source preflight now supports `AETHER_RELEASE=1` as a fail-closed release gate. It requires AVB release mode and all four externally managed AVB keys, a machine-readable kernel evidence file via `AETHER_KERNEL_SECURITY_EVIDENCE`, the generated kernel `.config` via `AETHER_KERNEL_CONFIG`, source evidence files via `AETHER_CVE_INVENTORY`, `AETHER_VENDOR_MODULE_MANIFEST`, `AETHER_FIRMWARE_MANIFEST`, `AETHER_SELINUX_POLICY_MANIFEST` and `AETHER_VINTF_REPORT`, an exact-device OTA partition inventory via `AETHER_OTA_PARTITION_INVENTORY`, a completed target-files ZIP via `AETHER_TARGET_FILES_ZIP`, the full product build log via `AETHER_BUILD_LOG`, and a physical Nord 2 validation matrix via `AETHER_DEVICE_VALIDATION_REPORT`. Kernel and OTA audits are invoked in release mode when these inputs are supplied. Missing inputs are hard errors; normal engineering preflight remains non-release and reports the same unresolved items as warnings/review blockers. Synthetic CI fixtures test that release mode rejects missing evidence; they do not constitute actual Nord 2 evidence.


### 21. Full Android build and physical-device release evidence

`tools/aether-release-artifact-audit.py` is a hard release gate. It validates the target-files ZIP, checks CRC integrity and required boot/recovery/DTBO/vbmeta/dynamic-partition images, confirms AETHER 27.3.1, `denniz`, Android 16/API 36 and OnePlus Nord 2 5G build properties, confirms the target-files APK certificate inventory marks AetherLauncher as platform-signed and rejects AOSP test-key provenance, checks A-only/dynamic-partition build metadata, and rejects known GMS payload filenames. It also requires the full Android build log to contain the successful completion marker and `aether_op6893` product target.

The physical-device JSON report must identify `denniz`, confirm that it was tested on hardware, match the target-files build fingerprint and SHA-256 hashes of both the target-files ZIP and build log, include only a SHA-256 hash of the device serial, and mark every required hardware/security test as passed: boot, recovery, RIL, Wi-Fi, Bluetooth, camera, NFC, GPS, fingerprint, audio, microphone, speaker, charging, vibration, sensors, display, touchscreen, rotation, notifications, calls, SMS, USB OTG, storage, AOD, thermal, suspend, encryption, SELinux, AVB and OTA. A source-only CI success or synthetic fixture is not device validation. `tools/aether-device-validation-report.example.json` documents the required JSON shape and intentionally contains `not_run` values so it cannot pass the release audit. This gate deliberately remains unsatisfied until a real full Android product build and physical Nord 2 test run exist.

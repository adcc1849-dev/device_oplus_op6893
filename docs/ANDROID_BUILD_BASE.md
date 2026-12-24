# AETHER Android platform build base

## Identified platform base

The device tree's product inheritance and dependency branches point to the
LineageOS 23.2 platform family. The public `LineageOS/android` manifest
branch `lineage-23.2` resolves to manifest commit
`34807ee765957d43e81407d7f8cf03fdf77f7009`. That manifest declares the
AOSP base tag `android-16.0.0_r4` and default project revision
`refs/heads/lineage-23.2`.

The repository records that manifest commit and the critical device, vendor
and kernel revisions in
`configs/compatibility/aether-platform-build-lock.json`.

## Initial source checkout

On a Linux build host with the required disk/RAM capacity:

```sh
mkdir -p ~/aether-android && cd ~/aether-android
repo init -u https://github.com/LineageOS/android.git \
  -b lineage-23.2 --manifest-name default.xml
repo sync -c -j4
```

Then add the AETHER device tree and exact critical dependencies using the
recorded revisions. The platform manifest still references branch heads for
most projects, so after all projects are synced and before compiling, freeze
the actual resolved revisions:

```sh
repo manifest -r -o aether-build-manifest.lock.xml
sha256sum aether-build-manifest.lock.xml
```

Retain that lock file and its digest with every build log and target-files
artifact. A branch name alone is not a reproducible source snapshot.

## Build command

From the root of the fully synced source tree:

```sh
bash device/oplus/op6893/tools/aether-build.sh
```

The script runs source preflight, checks the vendor source pin, selects
`aether_op6893-userdebug`, and invokes `mka target-files-package`. It does
not create an OTA package because the OTA writer is intentionally fail-closed
until the DN2101 partition and AVB chain are verified.

## Build infrastructure reality

This repository does not contain the Android platform source tree. The
existing GitHub Actions workflow performs source audits and selected app
compilation only; it is not a complete Android build. A full Android 16
product build needs a substantial Linux workspace, storage, RAM and build
time. A standard GitHub-hosted runner is not treated as sufficient without
measuring actual available disk and memory and successfully completing the
build. The phone-only installation constraint does not imply that the
Android OS itself can be compiled on the CMF helper phone.

## Acceptance artifacts

A completed build attempt must retain:

- revision-locked `repo manifest -r` output and SHA-256;
- complete `mka target-files-package` log;
- target-files ZIP and image inventory;
- built kernel config and kernel image hashes;
- AOSP `checkvintf` report against the actual A.20 vendor/ODM manifests;
- image sizes compared with the freshly captured DN2101 partition inventory;
- AVB image/descriptors and unlocked-bootloader verification results.

A successful compilation alone does not prove the image boots on the DN2101.

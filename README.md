Device tree for the OnePlus Nord 2 5G (denniz) - Realme X7 Max 5G (cupida)
=================================================

The OnePlus Nord 2 5G (codenamed denniz) and the Realme X7 Max 5G (codenamed cupida) are mid-range smartphones from OnePlus and Realme, released in 2021.

This device tree commonizes them under the codename op6893.

| Basic                   | Spec Sheet                                                                                                                     |
| -----------------------:|:------------------------------------------------------------------------------------------------------------------------------ |
| CPU                     | Octa-core                                                                                                                      |
| Chipset                 | MediaTek MT6893 Dimensity 1200-AI 5G (6 nm)                                                                                    |
| GPU                     | Mali-G77 MC9                                                                                                                   |
| Memory                  | 6/8/12 GB RAM                                                                                                                  |
| Shipped Android Version | Android 11 ( OxygenOS 11.3 )                                                                                                   |
| Storage                 | 128/256 GB                                                                                                                     |
| Battery                 | Li-Po 4500 mAh, non-removable                                                                                                  |
| Display                 | Fluid AMOLED, 90Hz, HDR10+ 1080 x 2400 pixels, 20:9 ratio (~409 ppi density)                                                   |
| Camera (Back)(Main)     | 50 MP, f/1.9, 24mm (wide), 1/1.56", 1.0µm, PDAF, OIS ,8 MP, f/2.3, 119˚ (ultrawide) 2 MP, f/2.4, (monochrome)                  |
| Camera (Front)          | 32 MP, f/2.5, (wide), 1/2.8", 0.8µm                                                                                            |

![image](https://fdn2.gsmarena.com/vv/pics/oneplus/oneplus-nord-2-5g-1.jpg)

## AETHER OS 27.3.1 (Nord 2 fork)

This fork adds the `aether_op6893` product target for the OnePlus Nord 2 5G (DN2101 / denniz). It is an early engineering fork, not a tested or installable release. The AETHER-specific build and device validation blockers are tracked in [AETHER_RELEASE_GATES.md](AETHER_RELEASE_GATES.md).

**Build/flash status:** no successful AETHER build, device boot test, hardware validation, or OTA validation has been recorded. Do not flash this source as a ROM.

## Source-tree preflight

After syncing the Android manifest and device dependencies, run the static AETHER guardrail from the Android source root:

```sh
TARGET_PRODUCT=aether_op6893 bash device/oplus/op6893/tools/aether-preflight.sh
```

The script checks target selection, required local dependencies, GMS/OTA policy, and known insecure or unverified release settings. Warnings are intentional release blockers, not proof that a build is safe. The script does not compile, boot, or validate hardware.

To exercise the preflight's pass/fail behavior in an isolated synthetic source tree (no full Android checkout required), run:

```sh
bash device/oplus/op6893/tools/test-aether-preflight.sh
```

The product also exports namespaced `ro.aether.*` identity properties. These identify the engineering build and do not alter or spoof the Android build fingerprint.

# AETHER Camera — iPhone-Comparable Quality Engineering Plan

## Objective and engineering boundary

The target is consistently excellent point-and-shoot photography and video, with predictable color, reliable focus/exposure, useful HDR, low-light detail, portrait segmentation, and stable video. The comparison target must name an exact iPhone model and iOS camera version. "iPhone quality" is not a measurable single specification.

AETHER cannot change the Nord 2's physical sensor area, lens aperture, optical stabilization hardware, ISP silicon, readout speed, or thermal envelope. Software can improve tuning and processing only within those hardware and vendor-HAL limits. Do not promise parity with a newer iPhone before controlled testing; a defensible initial target is to maximize the Nord 2 hardware and avoid regressions against its stock camera.

## Hardware and provenance gates

- Confirm every physical rear/front sensor ID from the actual DN2101 handset, not a related Realme model or a blob filename.
- Match sensor IDs to the exact project-20827 camera configuration, tuning files, mode libraries, calibration data, and firmware extraction source.
- Trace the active Camera HAL and vendor processing stack. Record which component selects each sensor/mode and which vendor libraries it loads.
- Preserve OIS/EIS, PDAF/laser/CAF, flash, multi-camera switching, and vendor 3A integration where the hardware exposes them.
- Do not copy tuning from another handset merely because it uses the same sensor family. Module vendor, lens, actuator, calibration and board integration can differ.
- Record blob hashes and source firmware build for every release candidate.

## Controlled comparison protocol

For every comparison, record the exact AETHER build fingerprint, firmware build, camera app version, sensor/module identity, selected lens, mode, resolution, frame rate, stabilization mode, scene illumination, temperature, and whether processing completed before capture. Use the same tripod position, framing, scene, lighting, and capture time. Lock equivalent exposure/white-balance conditions where possible; also run a separate point-and-shoot test with automatic controls enabled.

The reference must identify an exact iPhone model, camera app version, lens, and settings. Compare original full-resolution files, not screenshots, social-media uploads, or resized previews. Keep untouched originals and metadata. Run at least three captures per condition and report median results plus failures.

## Required quality matrix

| Area | Required scenarios | Evidence to retain |
|---|---|---|
| Main rear stills | daylight detail, foliage/text, backlight, skin tones, moving subjects | original JPEG/HEIF, exposure metadata, crop-level detail review |
| HDR | high-contrast outdoor scene, indoor window, faces against bright background | highlight clipping, shadow noise, ghosting, tone-map consistency |
| Low light | dim static scene, moving subject, mixed artificial light | shutter/ISO, blur, noise, detail, color cast, capture latency |
| Portrait | hair, glasses, edges, foreground occlusion, multiple people | segmentation errors, edge halos, depth consistency |
| Ultrawide / secondary cameras | daylight, indoor, lens transitions | color/exposure match, focus, distortion, lens-switch reliability |
| Front camera | daylight, backlight, indoor, video calls | skin tone, exposure, detail, face focus |
| Video | 4K and supported lower resolutions at each advertised frame rate | dropped frames, bitrate, frame pacing, exposure/focus stability |
| Stabilization | walking, panning, stationary handheld, low light | crop, jitter, rolling-shutter artifacts, OIS/EIS behavior |
| Autofocus / shutter | near-to-far transitions, low contrast, moving subjects | focus acquisition time, misses, shutter-to-capture latency |
| Flash | close portrait, distant subject, mixed ambient light | exposure, color, focus reliability |
| Audio | rear/front video in quiet and noisy environments | clipping, wind handling, channel consistency, sync |
| Reliability | repeated captures, camera switching, app background/foreground, thermal soak | crashes, HAL errors, memory pressure, thermal throttling |

## Release acceptance

- All supported advertised camera modes must open and capture without HAL crash, service restart, corrupt output, or unexplained black frames.
- No sensor may be advertised unless it is physically present and verified on DN2101.
- Autofocus, flash, lens switching, portrait, night and stabilization claims require successful physical-device test evidence.
- Compare output against the stock DN2101 camera first. AETHER must not regress core stock functionality without an explicit, documented trade-off.
- For iPhone comparisons, publish per-scene results and failure cases. Do not collapse the result into a single subjective score.
- Any tuning change must be tied to a blob/config diff and repeated on-device regression run. Keep a known-good rollback set.
- Camera quality claims remain **unverified** until original capture samples and test reports are attached to the exact build revision.

## Current status

The repository's static camera audit checks project identity, active sensor-to-tuning/mode-library filename coverage, hashes and evidence provenance. It does not inspect proprietary binary behavior or image quality. The current manifest still contains RMX3031-sourced camera entries while the device camera config identifies project 20827. Filename coverage is not proof of calibration compatibility. Physical sensor/module IDs, exact source firmware provenance, HAL runtime behavior, and controlled photo/video comparisons are not yet established.

No camera tuning has been changed blindly. The next safe step is to obtain a complete DN2101 stock firmware extraction and physical camera test corpus, then map each active sensor, HAL dependency and calibration blob before changing tuning.

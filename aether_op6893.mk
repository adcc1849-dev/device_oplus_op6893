#
# AETHER OS 27.3.1 — OnePlus Nord 2 5G (denniz)
# SPDX-License-Identifier: Apache-2.0
#

# Disable Google Mobile Services before common product inheritance.
WITH_GMS := false

# AETHER does not ship a preinstalled root manager or su binary.
WITH_SU := false

$(call inherit-product, $(SRC_TARGET_DIR)/product/core_64_bit.mk)
$(call inherit-product, $(SRC_TARGET_DIR)/product/full_base_telephony.mk)

# Device configuration
$(call inherit-product, device/oplus/op6893/device.mk)

# Evolution X / LineageOS platform base (GMS disabled above).
$(call inherit-product, vendor/lineage/config/common_full_phone.mk)

# AETHER product identity
PRODUCT_NAME := aether_op6893
PRODUCT_DEVICE := op6893
PRODUCT_BRAND := OnePlus
PRODUCT_MODEL := OnePlus Nord 2 5G
PRODUCT_MANUFACTURER := OnePlus

# Device-specific UI defaults
TARGET_SCREEN_WIDTH := 1080
TARGET_SCREEN_HEIGHT := 2400
TARGET_BOOT_ANIMATION_RES := 1080
TARGET_HAS_UDFPS := true
TARGET_SUPPORTS_QUICK_TAP := true
PERF_ANIM_OVERRIDE := true

# Expose a truthful, namespaced AETHER build identity without spoofing
# Android's build fingerprint or vendor/device properties.
PRODUCT_PRODUCT_PROPERTIES += \
    ro.aether.version=27.3.1 \
    ro.aether.codename=denniz \
    ro.aether.release_channel=engineering

# Do not define PRODUCT_GMS_CLIENTID_BASE; AETHER ships without GMS.

# AETHER Home is installed as a HOME candidate. Launcher3QuickStep may remain
# present for system recents; Android may ask the user to choose a HOME app on first boot.
PRODUCT_PACKAGES += \
    AetherLauncher

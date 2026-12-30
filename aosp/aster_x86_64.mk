# Android 11 emulator ONLY. No T08 kernel, vendor firmware or bootloader.
$(call inherit-product, $(SRC_TARGET_DIR)/product/aosp_x86_64.mk)
$(call inherit-product, vendor/aster/home/aster.mk)
PRODUCT_NAME := aster_x86_64
PRODUCT_DEVICE := generic_x86_64
PRODUCT_BRAND := Aster
PRODUCT_MODEL := Aster Lab
PRODUCT_COPY_FILES += vendor/aster/home/bootanimation.zip:$(TARGET_COPY_OUT_PRODUCT)/media/bootanimation.zip

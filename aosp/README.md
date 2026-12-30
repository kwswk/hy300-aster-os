# Aster Home for AOSP

This is an optional source module for an existing Android product. The first target is Android 11 (API 30), matching the T08 vendor environment. It contains no kernel, bootloader, vendor binaries or flashable image.

## Stage the launcher

From the Aster checkout, point AOSP_ROOT at a separate Linux AOSP tree. Supply ZXing Core 3.5.3 or let the script locate it in the Gradle cache.

```sh
python3 aosp/stage.py "${AOSP_ROOT:?}/vendor/aster/home" --zxing /path/to/core-3.5.3.jar
```

The script copies only the app source, assets, manifest, resources, build definitions and pinned dependency. It refuses an existing destination. Keep the whole Aster checkout outside the Android source tree.

## Integrate on a disposable test product

In the test product makefile add

```make
$(call inherit-product, vendor/aster/home/aster.mk)
```

From the Android tree, source build/envsetup.sh, select the test product with lunch, then run `m AsterHome`. Build the product image separately. Keep the original Home available and select Aster manually for initial testing. No platform privileges are requested. Product signing can differ from an existing local installation. Do not use the Mac update installer across different signing keys.

## Validation before a device build

- Test Home selection, app installation and launch, favorite persistence, D-pad, keyboard and recovery on a disposable Android image. AOSP alone does not include Play Store or Google Play services.
- Match the exact T08 QZ vendor kernel, partition map, display service, thermal control, Wi-Fi, HDMI, audio and video decoders. Check the eight keystone readings without changing them. A generic Android image cannot supply the Hotack service.
- Establish a tested stock recovery path before any device work. No flashing is part of staging.

Local checks covered Java compilation with SDK 37, Android 11 resource linking with the Robolectric framework, and simulated helper paths. The Soong module and product image still need a full Android build and hardware validation.

## Aster Lab emulator (Android 11, x86_64)

Use a clean Android 11 Linux checkout, for example android-11.0.0_r1. This is an emulator target with a stock fallback launcher. Never flash emulator output on a projector.

Install Pillow 9.1 or later for the original 24 fps boot animation. From this repository, stage into an empty location. The source tree may also be staged on a Mac and copied to Linux preserving vendor/aster/home. Add --zxing /path/to/core-3.5.3.jar to both Python commands when the Gradle cache is unavailable.

```bash
python3 -B aosp/check.py
python3 -B aosp/stage.py --emulator "${AOSP_ROOT:?}/vendor/aster/home"
cd "$AOSP_ROOT"
source build/envsetup.sh
lunch aster_x86_64-userdebug
m AsterHome
m
emulator -skin 1280x720
```

In another terminal with adb available, run from the Aster repository after Android boots and the lock screen is dismissed.

```bash
adb devices
bash aosp/smoke.sh emulator-5554
```

Test the default Home chooser, open Android settings, install a test APK, pin it and launch it. Confirm favorites survive a restart. The emulator uses local movies, display and storage shortcuts. The phone server starts disabled. Hardware picture controls and Mac-assisted correction require a physical device. The boot animation is scoped to the lab product.

The emulator makefiles follow the [Android 11 x86_64 product](https://github.com/aosp-mirror/platform_build/blob/android-11.0.0_r1/target/product/aosp_x86_64.mk) and [Android product configuration guide](https://source.android.com/docs/setup/create/new-device). A successful offline stage or launcher test does not verify Soong, image generation or boot.

### Local Lab remote

In Aster Lab select Phone and press OK to enable the remote. With the emulator serial confirmed by the smoke test, run
```bash
adb -s emulator-5554 forward --no-rebind tcp:8788 tcp:8788
```
Open http://127.0.0.1:8788/ on the development computer and enter the code shown in Lab. Use this exact address so the browser origin matches. The Lab server listens on emulator loopback only. A physical phone cannot scan a loopback address. The physical projector still uses Wi-Fi pairing. In other apps Lab offers volume, playback and Home. Return to Aster to navigate. Stop the remote from Phone and remove the forwarding with `adb -s emulator-5554 forward --remove tcp:8788`.

## T08 hardware check

With an already authorized ADB connection, run the read-only report from the repository root.

```sh
python3 outputs/Aster/projection.py 192.168.1.212:5555
```

The earlier device inventory reported Wi-Fi ID `C8A1:0082`. The [Linux T08 profile](https://github.com/well0nez/allwinner-h713-linux/blob/main/boards/hy300-t08/README.md) lists `5449:0145`. Check the live result before choosing drivers. Missing fields remain unknown. Even a matching ID cannot establish panel timing, board revision, boot compatibility or recovery support.

Aster records corners clockwise from top left. Map bottom corners by name when comparing driver data. Keep Android factory zoom separate from the optional vendor aspect hint `zoom_scale`. The [other HY300 Android study](https://github.com/carlosbrito92/hy300-projector-re/blob/main/DOCUMENTACAO-PROJETOR.md) concerns a different build. Verify the compositor and vendor interfaces on this unit before planning system-wide correction. Keep the original firmware and a verified recovery path before testing any board image.

## April T08 firmware development build

This offline workflow produces a **pre-signing ext4 filesystem only**. Never flash it. It is missing the Android Verified Boot tree, error correction data, signed parent metadata and device packaging. The input is the user-supplied April 19 Android 11 IMAGEWTY file. Its local SHA-256 identifies the exact build used for testing and does not establish provenance or a match to the July projector.

The extractor checks the sparse super image and the single linear product_a extent against the logical partition table, then checks the entire image digest. The builder requires the exact stock product hash. It works without mounts and keeps the source unchanged. It adds a regular system APK under /product/app and a boot animation under /product/media with the stock system file context. It keeps the original Home, does not grant privileged permissions and does not force the Home preference. The factory boot logo and Android's actual animation selection are separate. Mac-assisted features still require the companion.

Use Python 3.10+, Pillow, bsdtar with RAR5 support, e2fsprogs, OpenJDK and Android SDK build tools. Allow at least 2 GiB free. From the repository root on the development Mac, with RAR set to the original archive path, use new output paths for each run.

```bash
set -eo pipefail
export JAVA_HOME=/opt/homebrew/opt/openjdk/libexec/openjdk.jdk/Contents/Home
export PATH="/opt/homebrew/opt/e2fsprogs/sbin:$HOME/Library/Android/sdk/build-tools/36.0.0:$PATH"
bash outputs/Aster/build.sh
bsdtar -xOf "${RAR:?}" HY300_T08_OTA_2024-04-19-2028.img | python3 -B aosp/t08_extract.py work/april-product.img
python3 -B aosp/t08_product.py work/april-product.img outputs/Aster-T08-Lab
python3 -B aosp/t08_check.py outputs/Aster-T08-Lab
```

Keep the resulting vendor files private. The manifest records the local input and output digests. The checks verify filesystem consistency, APK signature and package, and the boot ZIP. They cannot verify bootability or live hardware. Before any release, validate board and panel compatibility, use a trusted vendor signing and packaging process and establish a recovery path for the installed build.

The April image carries the stock product hashtree descriptor directly in signed top-level vbmeta.fex. Its 240 bytes matched the descriptor in the original product footer metadata. A signed APK alone cannot update that binding.

### April privacy build

The builder retains SN_and_MAC by default for compatibility. Add `--exclude-factory` to the product build to clear and verify the April utility’s data blocks and compiled artifacts in the private working copy before unlinking them. The stock copy stays intact. The utility requests Internet and boot permissions. Its package name appears in [community reports](https://github.com/micha102/hy300pro-debloat), but the April APK did not establish proxy activity. The omission is precautionary. The factory test application refers to it, so its identifier provisioning function may be unavailable. Ordinary projection and device setup still require hardware tests.

The offline review compared 106 stock APKs (86 system, 19 product including overlays, one vendor overlay) against the four package names and SHA-256 values in [the HY300 Pro+ report](https://github.com/zane-programs/reversing-with-claude-code/blob/master/projector-malware/FINDINGS.md). None matched. The OTA updater is a separate component and remains present. Static checks cannot exclude repackaged code, native services, runtime downloads or differences in the July installation. The previous lab artifact predates this exclusion. Use a fresh output folder for each variant.

## Verification and audit

Run the following after the signed app build. The first command packages the launcher and Mac helper only. The filesystem commands operate on a separate April development artifact.

```bash
python3 -B aosp/package_update.py
python3 -B aosp/t08_product.py work/april-product.img outputs/Aster-T08-Privacy-v2 --exclude-factory
python3 -B aosp/t08_check.py outputs/Aster-T08-Privacy-v2
python3 -B work/auditapps.py outputs/Aster-T08-Privacy-v2/product.pre-avb.ext4 --out work/product-audit.json
```

Use the audit command separately on each available unmounted ext4 partition. It inventories files and symlinks, reads manifests and permissions, and searches native files, scripts, resources and bounded nested ZIPs. Check the errors and omissions arrays. Encrypted entries, very large archives and embedded filesystem payloads can be skipped. String matches include ordinary package names and common Android APIs. They require manual review. The product scan does not cover a live device, other partitions or runtime downloads.

The generated manifest is a consistency record. It is not signed and cannot establish publisher trust. Keep the APK signing key private and verify the signing identity separately for deployment. The factory-test APK declares a boot receiver and calls WriteSN from a test activity. The April WriteSN manifest has no receiver or service. Validate first boot and provisioning before considering the exclusion build for hardware.

To inspect the other April partitions, pipe the same original RAR member into `aosp/t08_extract.py` with `--partition system_a` or `--partition vendor_a` and a fresh destination. Run `work/auditapps.py` on each extracted image separately. Use `python3 -B aosp/test_t08.py` to test the rejection paths without any vendor images.

The April /system/etc/init/qw.rc and /vendor/etc/init/dbgserver.rc request root services in core and late_start. This alone does not establish malicious behavior or July runtime state. The read-only projection report queries both init states and the reported verified boot properties. Missing values remain unknown.

## HY300 February 2025 engineering build

This profile uses the 202407181544 → 202502201943 incremental OTA. It stays on Android 11, security patch 2022-02-05. The product filesystem retains the original apps and adds Aster Home as a regular HOME candidate. It uses a palette-based boot animation within the original filesystem size. The vendor may still select its own launcher or animation.

Use Python 3.11+, Pillow, Android build tools, Java, e2fsprogs, Go, Rust, Git and liblzma (Homebrew xz on macOS). Start with a current signed outputs/Aster/Aster.apk and the exact July source images in work/feb named product.img, system.img, vendor.img, boot.img, vendor_boot.img, dtbo.img, vbmeta.img, vbmeta_system.img and vbmeta_vendor.img. The custom partition has no source dependency. Use fresh destination paths. The decoder builds payload-dumper-go with a local puffdiff helper for the vendor's PUFFDIFF operations.

```sh
set -eu
ota=outputs/HY300-OTA/no_recovery_202407181544_202502201943_update.zip
echo "6191ad8f119a6e1c354c06aa5128c7ea412f6df2876b6a9700d2c83901c09942  $ota" | shasum -a 256 -c -
sh aosp/feb_decoder.sh work/decoder
export PATH="$PWD/work/decoder/puff/target/release:$PATH"
work/decoder/extract -old work/feb -o work/feb/new "$ota"
out=outputs/Aster-T08-February
python3 aosp/t08_product.py work/feb/new/product.img "$out"
python3 aosp/t08_check.py "$out"
python3 aosp/feb_bundle.py "$ota" work/feb/new "$out" "$out-engineering.zip"
```

Keep the resulting archive local. The bundle verifies all ten stock target hashes and checks the archived bytes again. Stock verification metadata cannot authenticate the replacement product. The archive is neither an OTA nor a full flash image. OEM signing, parent metadata, device packaging and hardware testing remain required.

### Offline development signature

A separate lab build signs a new top-level vbmeta using your own development key. It retains both stock child chains and the stock partition sizes. It does not change the projector's trust configuration. The locked projector will reject the lab key. These images are for offline validation only.

After the previous steps, use the pinned [AOSP avbtool](https://android.googlesource.com/platform/external/avb/+/refs/tags/android-14.0.0_r1/avbtool.py) and the local FEC adapter. The adapter supports only the February product geometry. Keep the private key outside the output and source control. The example creates a fresh key directory once.

```sh
set -eu
umask 077
mkdir work/lab-keys
openssl genrsa -out work/lab-keys/development.pem 2048
curl -fsSL 'https://android.googlesource.com/platform/external/avb/+/refs/tags/android-14.0.0_r1/avbtool.py?format=TEXT' -o work/avbtool.b64
python3 -m base64 -d work/avbtool.b64 > work/avbtool.py
sh aosp/feb_fec.sh work/decoder
export PATH="$PWD/work/decoder:$PATH"
python3 aosp/feb_dev.py work/avbtool.py work/feb/new outputs/Aster-T08-February work/lab-keys/development.pem outputs/Aster-February-dev
(cd outputs/Aster-February-dev && shasum -a 256 -c SHA256SUMS)
```

The development directory contains ten partition images, the public key, a warning and checksums. Only product and top-level vbmeta differ from the stock reference. No user partition, OEM key, factory flash container or installation scripts are included.

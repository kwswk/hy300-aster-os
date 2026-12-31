# Aster OS 6.12

Android launcher, paired phone remote and Mac companion for the HY300 H713 T08 projector. Includes five synced favorites, SmartFit, camera-assisted alignment, picture controls and live input. Runs on the existing Android firmware.

[Controls and device notes](outputs/Aster/README.md)

## Build on macOS

Use Apple Silicon Homebrew OpenJDK, Android SDK platform android-37.0 and build tools 36.0.0. The build expects ZXing Core 3.5.3 in the local Gradle cache. Check the SDK paths in the build script.

```sh
bash outputs/Aster/build.sh
```

The build creates outputs/Aster/Aster.apk. A fresh checkout generates a new signing key. To update an existing installation, restore its original private work/key.jks and work/pass before building. Keep both files private and backed up. The update installer requires Aster already installed and active.

## Device setup

This project targets one projector at 192.168.1.212. Review the address in the Python and command files before use. The Mac helper needs Python 3 and an authorized ADB connection. Use only on a trusted private network. The phone remote uses plain HTTP. Avoid entering passwords or one-time codes.

## Offline checks

```sh
python3 -B work/test_projection.py
python3 -B work/v6test.py
python3 -B work/mock-install.py
node work/check-trim.cjs
```

The phone test uses Playwright with Chromium and simulated responses. Run `node work/v61phone.cjs`. For SmartFit, run `bash work/rowtest.sh` to generate the chart and then `node work/test-fit.cjs` with Playwright installed. Set CHROMIUM_PATH for a custom Chromium executable. The Android tests in work/rowtest.sh depend on a local Robolectric cache and Android 11 instrumented SDK in work/robosdk. Generated builds, caches, session data and calibration backups are excluded. Physical picture controls and input acceleration still require testing on the target device.

## AOSP integration

See the [optional Aster Home product module](aosp/README.md) for source staging and hardware prerequisites.

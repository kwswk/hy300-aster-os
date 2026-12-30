#!/usr/bin/env bash
# Exercise a running Aster Lab emulator. Never choose the first available device.
set -euo pipefail
serial=${1:-}
[[ $serial =~ ^emulator-[0-9]+$ ]] || { echo "Specify an emulator serial, e.g. emulator-5554" >&2; exit 2; }
device(){ adb -s "$serial" shell "$@" | tr -d '\r'; }
[[ $(device getprop ro.kernel.qemu) == 1 && $(device getprop ro.product.name) == aster_x86_64 ]] || { echo 'Expected the Aster Lab emulator' >&2; exit 3; }
[[ $(device getprop sys.boot_completed) == 1 ]] || { echo 'Wait for Android to finish booting' >&2; exit 4; }
device pm path local.aster.tv | grep -E '^package:/(system/)?product/app/AsterHome/AsterHome.apk$'
device am start -W -n local.aster.tv/.Home | grep -F 'Status: ok'
device dumpsys window | grep -E 'mCurrentFocus=.*local\.aster\.tv/.*Home'
echo 'Aster Lab product, installed path and Home focus verified.'

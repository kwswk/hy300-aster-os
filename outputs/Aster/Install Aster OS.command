#!/bin/bash
set -eu
cd "$(dirname "$0")"
export PATH="/opt/homebrew/bin:$PATH"
target=192.168.1.212:5555
device(){ /opt/homebrew/bin/adb -s "$target" "$@"; }
stop_install(){ printf '%s\n' "$*" >&2; exit 1; }
echo "Checking the paired HY300. Keep the projector on and at Aster Home."
/opt/homebrew/bin/adb connect "$target"
[[ "$(device shell getprop ro.product.model)" == HY300 ]] || stop_install 'Check the projector address and ADB authorization.'
device shell pm path local.aster.tv | grep -q '^package:' || stop_install 'Existing Aster installation not found.'
device shell dumpsys window | grep mCurrentFocus | grep -q 'local.aster.tv/local.aster.tv.Home' || stop_install 'Return to Aster Home and wait for all adjustments to finish.'
umask 077
mkdir -p "../../work"
before="$(device shell 'getprop | grep persist.display.keystone_' | sort)"
[[ "$(echo "$before" | grep -c keystone_)" == 8 ]] || stop_install 'Could not read all eight corner values.'
printf '%s\n' "$before" > "../../work/keystone-$(date +%Y%m%d-%H%M%S).txt"
device install -r Aster.apk
device shell dumpsys package local.aster.tv | grep -Eq 'versionName=6[.]12([[:space:]]|$)' || stop_install 'Aster OS 6.12 was not installed.'
device shell am start -W -a android.intent.action.MAIN -c android.intent.category.HOME -n local.aster.tv/.Home
sleep 3
device shell dumpsys window | grep mCurrentFocus | grep -q 'local.aster.tv/local.aster.tv.Home' || stop_install 'Check Aster Home before continuing. Restore Home.command switches back to the original launcher.'
[[ "$before" == "$(device shell 'getprop | grep persist.display.keystone_' | sort)" ]] || stop_install 'The corner readings changed. Check calibration before continuing.'
./Stop\ Remote.command || true
sleep 2
./Start\ Remote.command
sleep 5
device reverse --list | grep -q 'tcp:8790 tcp:8790' || stop_install 'Aster OS is installed. Check the Mac helper and Wi-Fi.'
curl --noproxy 192.168.1.212 -fsS --connect-timeout 3 --max-time 8 http://192.168.1.212:8788/ | grep 'ASTER OS' >/dev/null || stop_install 'Check Phone on Aster Home to enable the remote.'
echo "Aster OS 6.12 is running. Corners match. Refresh your phone remote."

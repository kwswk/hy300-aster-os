#!/bin/bash
cd "$(dirname "$0")"
/opt/homebrew/bin/adb connect 192.168.1.212:5555
launchctl submit -l local.aster.remote -- /opt/homebrew/bin/python3 "$PWD/remote.py"

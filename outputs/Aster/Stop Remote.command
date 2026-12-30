#!/bin/bash
launchctl remove local.aster.remote
/opt/homebrew/bin/adb -s 192.168.1.212:5555 reverse --remove tcp:8790 2>/dev/null || true

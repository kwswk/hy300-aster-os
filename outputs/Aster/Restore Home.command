#!/bin/bash
/opt/homebrew/bin/adb connect 192.168.1.212:5555
/opt/homebrew/bin/adb -s 192.168.1.212:5555 shell cmd package set-home-activity com.htc.htclauncherhighenglishd08/com.htc.activity.HomeActivity && /opt/homebrew/bin/adb -s 192.168.1.212:5555 shell input keyevent HOME

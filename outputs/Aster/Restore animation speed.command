#!/bin/bash
/opt/homebrew/bin/adb -s 192.168.1.212:5555 shell 'settings put global window_animation_scale 1.0; settings put global transition_animation_scale 1.0; settings delete global animator_duration_scale'

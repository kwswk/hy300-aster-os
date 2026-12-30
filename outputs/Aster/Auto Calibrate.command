#!/bin/bash
set -eu
cd "$(dirname "$0")"
export PATH="$HOME/.local/bin:/opt/homebrew/bin:$PATH"
adb connect 192.168.1.212:5555
uv run -q --offline --no-project --with opencv-python-headless --python 3.12 python calibrate.py "$@"

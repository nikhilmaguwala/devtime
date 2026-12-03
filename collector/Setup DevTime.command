#!/bin/sh
# Double-click on macOS.
cd "$(dirname "$0")" || exit 1
python3 setup_devtime.py
printf '\nPress Enter to close.'
read -r _

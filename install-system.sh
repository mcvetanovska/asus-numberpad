#!/usr/bin/env bash
# System-wide part of the install. Needs sudo; run it yourself:
#     ./install-system.sh
# It does three things, and prints each command before running it:
#   1. installs python3-evdev from Ubuntu's own archive,
#   2. installs the udev rule that grants your login session access to the
#      touchpad, its hidraw node and /dev/uinput (see the README for why),
#   3. asks udev to re-apply rules so you don't have to reboot.
set -euo pipefail
cd "$(dirname "$0")"

run() { echo "+ $*"; "$@"; }

run sudo apt-get install -y python3-evdev
run sudo install -m 0644 udev/70-asus-numberpad.rules /etc/udev/rules.d/70-asus-numberpad.rules
run sudo udevadm control --reload-rules
run sudo udevadm trigger --action=change --subsystem-match=input --subsystem-match=hidraw --subsystem-match=misc

echo
echo "Done. Check access with:  getfacl -p /dev/uinput /dev/hidraw* 2>/dev/null | grep \"user:$USER\""

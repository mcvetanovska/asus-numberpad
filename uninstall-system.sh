#!/usr/bin/env bash
# Undo install-system.sh. Needs sudo; run it yourself.
# python3-evdev is left installed (other software may use it); remove it with
#     sudo apt-get remove python3-evdev
# if you want to.
set -euo pipefail

run() { echo "+ $*"; "$@"; }

run sudo rm -f /etc/udev/rules.d/70-asus-numberpad.rules
run sudo udevadm control --reload-rules
run sudo udevadm trigger --action=change --subsystem-match=input --subsystem-match=hidraw --subsystem-match=misc

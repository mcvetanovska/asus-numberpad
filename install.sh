#!/usr/bin/env bash
# Install the driver as a systemd *user* service (no sudo). Run
# ./install-system.sh first, once, for the udev rule and python3-evdev.
set -euo pipefail
repo="$(cd "$(dirname "$0")" && pwd)"
unit_dir="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"

mkdir -p "$unit_dir"
# The service runs the code straight from this folder: if you move the
# folder, run ./install.sh again.
sed "s|@REPO@|$repo|g" "$repo/systemd/asus-numberpad.service" > "$unit_dir/asus-numberpad.service"
systemctl --user daemon-reload
systemctl --user enable --now asus-numberpad.service
systemctl --user --no-pager status asus-numberpad.service || true

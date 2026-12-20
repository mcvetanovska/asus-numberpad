#!/usr/bin/env bash
# Remove the user service. Run ./uninstall-system.sh afterwards to remove the
# udev rule as well.
set -euo pipefail
unit_dir="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"
systemctl --user disable --now asus-numberpad.service 2>/dev/null || true
rm -f "$unit_dir/asus-numberpad.service"
systemctl --user daemon-reload
echo "Service removed."

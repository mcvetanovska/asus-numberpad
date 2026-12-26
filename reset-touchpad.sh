#!/bin/bash
# Reset the touchpad without restarting the laptop: disconnect it from its
# kernel driver and connect it again. Useful if it misbehaves after sleep.
# The numpad service notices the touchpad vanish and restarts itself.
set -euo pipefail

DEVICE="i2c-ASUE140A:00"
DRIVER="/sys/bus/i2c/drivers/i2c_hid_acpi"

if [ "$(id -u)" -ne 0 ]; then
    echo "Run it with sudo: sudo $0" >&2
    exit 1
fi
if [ ! -e "/sys/bus/i2c/devices/$DEVICE" ]; then
    echo "Touchpad $DEVICE not found; nothing changed." >&2
    exit 1
fi

if [ -e "$DRIVER/$DEVICE" ]; then
    echo "Disconnecting the touchpad..."
    echo "$DEVICE" > "$DRIVER/unbind"
    sleep 1
fi

for attempt in 1 2 3; do
    echo "Connecting it again (attempt $attempt)..."
    if echo "$DEVICE" > "$DRIVER/bind" && [ -e "$DRIVER/$DEVICE" ]; then
        echo "Done. Try the touchpad now."
        exit 0
    fi
    sleep 1
done

echo "The touchpad did not come back. Restart the laptop to recover it." >&2
exit 1

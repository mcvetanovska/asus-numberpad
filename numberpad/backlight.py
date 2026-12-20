"""Switch the NumberPad's light on and off.

ASUS doesn't document this. The asus-numberpad-driver project found that the
touchpad accepts a HID *feature report* with ID 0x0d:

    0x0d 0x14 0x03 <value> 0xad

with <value> 0x60 then 0x01 to switch the light on, 0x00 to switch it off,
and 0x41..0x48 to pick a brightness (only half and full are visible here). We send it through the
touchpad's own /dev/hidrawN node with the HIDIOCSFEATURE ioctl. The kernel
wraps it in the right i2c-hid packet and sends it to the touchpad only, so we
never need raw access to the i2c bus (which would let a program talk to every
chip on that bus).

Everything here is optional: if the hidraw node can't be found or opened, the
driver logs it once and carries on without the light.
"""

import fcntl
import glob
import logging
import os

log = logging.getLogger(__name__)

REPORT_ID = 0x0D
LIGHT_ON = (0x60, 0x01)   # 0x60 unlocks the NumberPad feature, 0x01 lights it
LIGHT_OFF = (0x00,)
# The reference project lists 8 brightness values (0x41..0x48) for this
# touchpad, but on the UX425QA the light shows only two levels, so we use the
# two ends: full and half.
BRIGHTNESS_FULL = 0x48
BRIGHTNESS_HALF = 0x41


def feature_report(value: int) -> bytes:
    return bytes([REPORT_ID, 0x14, 0x03, value, 0xAD])


def hidiocsfeature(length: int) -> int:
    """HIDIOCSFEATURE(len) from <linux/hidraw.h>: _IOC(READ|WRITE, 'H', 0x06, len)."""
    ioc_read_write = 3
    return (ioc_read_write << 30) | (length << 16) | (ord("H") << 8) | 0x06


def find_hidraw(input_sysfs_path: str):
    """Find /dev/hidrawN for an input device.

    `input_sysfs_path` is e.g. /sys/devices/.../0018:04F3:3134.0001/input/input8;
    two levels up is the HID device, whose hidraw/ folder names the node.
    """
    hid_dir = os.path.dirname(os.path.dirname(input_sysfs_path))
    nodes = glob.glob(os.path.join(hid_dir, "hidraw", "hidraw*"))
    return "/dev/" + os.path.basename(nodes[0]) if nodes else None


class Backlight:
    def __init__(self, hidraw_path):
        self.path = hidraw_path
        self.working = hidraw_path is not None
        if not self.working:
            log.warning("No hidraw node found for the touchpad; backlight disabled")

    def on(self):
        self._send(LIGHT_ON)

    def off(self):
        self._send(LIGHT_OFF)

    def brightness(self, half: bool):
        self._send((BRIGHTNESS_HALF if half else BRIGHTNESS_FULL,))

    def _send(self, values):
        if not self.working:
            return
        try:
            # Write-only is enough for the ioctl; we never read raw reports.
            fd = os.open(self.path, os.O_WRONLY)
            try:
                for value in values:
                    report = bytearray(feature_report(value))
                    fcntl.ioctl(fd, hidiocsfeature(len(report)), report)
            finally:
                os.close(fd)
        except OSError as e:
            log.warning("Backlight command failed on %s (%s); backlight disabled", self.path, e)
            self.working = False

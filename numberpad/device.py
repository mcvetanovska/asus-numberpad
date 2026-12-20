"""Find the touchpad's input device by its name."""

import os

TOUCHPAD_NAME = "ASUE140A:00 04F3:3134 Touchpad"


def find_touchpad(name: str = TOUCHPAD_NAME):
    """Return (event_path, sysfs_path) for the input device called `name`.

    /proc/bus/input/devices lists every input device as a block of lines:
        N: Name="ASUE140A:00 04F3:3134 Touchpad"
        S: Sysfs=/devices/platform/.../input/input8
        H: Handlers=mouse1 event5
    Reading it needs no special permission, unlike opening the devices.
    """
    with open("/proc/bus/input/devices") as f:
        blocks = f.read().split("\n\n")
    for block in blocks:
        fields = {}
        for line in block.splitlines():
            if len(line) > 3 and line[1] == ":":
                fields.setdefault(line[0], []).append(line[3:])
        if f'Name="{name}"' not in fields.get("N", []):
            continue
        sysfs = "/sys" + fields["S"][0].removeprefix("Sysfs=")
        handlers = fields["H"][0].removeprefix("Handlers=").split()
        event = next(h for h in handlers if h.startswith("event"))
        return os.path.join("/dev/input", event), sysfs
    return None

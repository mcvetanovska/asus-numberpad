"""Turn the key names used in layout.py into Linux key codes.

The numbers are the KEY_* constants from <linux/input-event-codes.h>. They are
written out here (instead of importing python-evdev) so this module and its
tests run without evdev installed.

Each name maps to a tuple of keys that are pressed together, in order, and
released in reverse: ("%") is Shift+5, every other name is a single key.
"""

KEY_BACKSPACE = 14
KEY_LEFTSHIFT = 42
KEY_5 = 6
KEY_KPASTERISK = 55
KEY_NUMLOCK = 69
KEY_KP7, KEY_KP8, KEY_KP9, KEY_KPMINUS = 71, 72, 73, 74
KEY_KP4, KEY_KP5, KEY_KP6, KEY_KPPLUS = 75, 76, 77, 78
KEY_KP1, KEY_KP2, KEY_KP3, KEY_KP0, KEY_KPDOT = 79, 80, 81, 82, 83
KEY_KPENTER = 96
KEY_KPSLASH = 98
KEY_KPEQUAL = 117
KEY_CALC = 140

KEY_COMBOS = {
    "0": (KEY_KP0,), "1": (KEY_KP1,), "2": (KEY_KP2,), "3": (KEY_KP3,),
    "4": (KEY_KP4,), "5": (KEY_KP5,), "6": (KEY_KP6,), "7": (KEY_KP7,),
    "8": (KEY_KP8,), "9": (KEY_KP9,),
    ".": (KEY_KPDOT,),
    "/": (KEY_KPSLASH,),
    "*": (KEY_KPASTERISK,),
    "-": (KEY_KPMINUS,),
    "+": (KEY_KPPLUS,),
    "=": (KEY_KPEQUAL,),
    "enter": (KEY_KPENTER,),
    "backspace": (KEY_BACKSPACE,),
    # There is no keypad "%" key; Shift+5 gives "%" on US and most other layouts.
    "%": (KEY_LEFTSHIFT, KEY_5),
}


def all_key_codes():
    """Every key code the virtual keypad may send (it must declare them up front)."""
    codes = {KEY_NUMLOCK, KEY_CALC}
    for combo in KEY_COMBOS.values():
        codes.update(combo)
    return sorted(codes)

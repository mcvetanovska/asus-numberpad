"""The event loop: read the touchpad, act on what gestures.py decides.

Devices involved:
  * the real touchpad (/dev/input/eventN): we read it always, and *grab* it
    (become its only reader) while NumberPad is on;
  * "asus-numberpad keypad": a virtual keyboard we create with uinput, which
    types the keys. The desktop switches its NumLock LED along with every
    other keyboard's, and the kernel shows that LED in /sys/class/leds, which
    is how we know whether NumLock is on without reading any real keyboard;
  * "asus-numberpad touchpad": a virtual copy of the touchpad. While the real
    one is grabbed, swipes, scrolls and clicks are replayed to it so the
    cursor keeps working;
  * the touchpad's hidraw node, for the backlight (backlight.py).
"""

import glob
import logging
import os
import select
import signal
import time

import evdev
from evdev import UInput, ecodes as e

from .backlight import Backlight, find_hidraw
from .device import find_touchpad
from .gestures import BRIGHTNESS, CALCULATOR, Do, Frame, Gestures
from .keys import KEY_CALC, KEY_COMBOS, KEY_NUMLOCK, all_key_codes
from .layout import UX425, Area

log = logging.getLogger(__name__)

# How many fingers each BTN_TOOL_* key means.
FINGER_TOOLS = {
    e.BTN_TOOL_FINGER: 1, e.BTN_TOOL_DOUBLETAP: 2, e.BTN_TOOL_TRIPLETAP: 3,
    e.BTN_TOOL_QUADTAP: 4, e.BTN_TOOL_QUINTTAP: 5,
}

TICK = 0.05  # seconds: how often to check the long-press while a finger is still


def _exit_on_signal(signum, frame):
    raise SystemExit(0)


class Driver:
    def __init__(self, backlight=True, passthrough=True):
        found = find_touchpad()
        if found is None:
            raise SystemExit("Touchpad not found in /proc/bus/input/devices")
        event_path, sysfs_path = found
        log.info("Touchpad: %s", event_path)
        self.touchpad = evdev.InputDevice(event_path)

        ax, ay = self.touchpad.absinfo(e.ABS_X), self.touchpad.absinfo(e.ABS_Y)
        area = Area(ax.min, ax.max, ay.min, ay.max)
        log.info("Touchpad area: %s", area)
        self.gestures = Gestures(UX425, area)

        self.keypad = UInput({e.EV_KEY: all_key_codes(), e.EV_LED: [e.LED_NUML]},
                             name="asus-numberpad keypad")

        self.pointer = None
        if passthrough:
            self.pointer = UInput.from_device(
                self.touchpad, name="asus-numberpad touchpad",
                input_props=self.touchpad.input_props())

        hidraw = find_hidraw(sysfs_path) if backlight else None
        self.backlight = Backlight(hidraw) if backlight else None
        self.half_brightness = False  # light starts at full brightness

        # What we know about the touchpad right now, updated event by event.
        self.x = self.y = 0
        self.touching = False
        self.button = False
        self.fingers = 0
        self.slot = 0

        self.frame_events = []   # events of the frame being read
        self.frame_slot = 0      # value of self.slot when that frame began
        self.held = []           # frames held back: (start slot, events)
        self.grabbed = False
        self.we_turned_numlock_on = False

    # -- main loop ----------------------------------------------------------

    def run(self):
        # systemd stops the service with SIGTERM; turn it into a normal exit
        # so the `finally` below releases the touchpad and turns the light off.
        signal.signal(signal.SIGTERM, _exit_on_signal)
        try:
            while True:
                ready, _, _ = select.select([self.touchpad.fd], [], [], TICK)
                if ready:
                    for ev in self.touchpad.read():
                        self.on_event(ev)
                # A still finger on the icon may send no events, so check the
                # long-press on a timer too. Only act if it fired: applying a
                # "nothing happened" result would throw away held-back frames.
                result = self.gestures.tick(time.monotonic())
                if result.toggled is not None:
                    self.apply(result, [])
        finally:
            self.shutdown()

    def on_event(self, ev):
        if ev.type == e.EV_SYN and ev.code == e.SYN_REPORT:
            frame = Frame(t=time.monotonic(), touching=self.touching, x=self.x, y=self.y,
                          fingers=self.fingers, button=self.button)
            events = self.frame_events + [ev]
            self.frame_events = []
            result = self.gestures.frame(frame)
            log.debug("%s -> %s", frame, result)
            self.apply(result, events)
            self.frame_slot = self.slot
            return

        self.frame_events.append(ev)
        if ev.type == e.EV_ABS:
            if ev.code == e.ABS_X:
                self.x = ev.value
            elif ev.code == e.ABS_Y:
                self.y = ev.value
            elif ev.code == e.ABS_MT_SLOT:
                self.slot = ev.value
        elif ev.type == e.EV_KEY:
            if ev.code == e.BTN_TOUCH:
                self.touching = bool(ev.value)
            elif ev.code == e.BTN_LEFT:
                self.button = bool(ev.value)
            elif ev.code in FINGER_TOOLS:
                if ev.value:
                    self.fingers = FINGER_TOOLS[ev.code]
                elif self.fingers == FINGER_TOOLS[ev.code]:
                    self.fingers = 0

    # -- acting on decisions -------------------------------------------------

    def apply(self, result, events):
        if result.do == Do.HOLD:
            self.held.append((self.frame_slot, events))
        elif result.do == Do.FORWARD:
            self.forward(self.held + [(self.frame_slot, events)])
            self.held = []
        else:  # DROP or NOTHING
            self.held = []

        if result.key:
            self.type_key(result.key)
        if result.action == CALCULATOR:
            # GNOME (and most desktops) open the calculator app on this key.
            log.info("Calculator")
            self.tap(KEY_CALC)
        elif result.action == BRIGHTNESS:
            self.next_brightness()
        if result.toggled is True:
            self.turn_on()
        elif result.toggled is False:
            self.turn_off()

        # Grab or release only between gestures, never mid-touch, so the
        # desktop never sees a finger land without seeing it lift.
        if not self.touching:
            self.sync_grab()

    def forward(self, frames):
        if self.pointer is None or not frames:
            return
        # The kernel only sends ABS_MT_SLOT when the slot changes, and the
        # virtual touchpad may have missed changes inside dropped taps, so
        # tell it which slot the first forwarded frame is about.
        log.debug("forwarding %d frame(s)", len(frames))
        self.pointer.write(e.EV_ABS, e.ABS_MT_SLOT, frames[0][0])
        for _, events in frames:
            for ev in events:
                self.pointer.write(ev.type, ev.code, ev.value)

    def sync_grab(self):
        want = self.gestures.enabled
        if want and not self.grabbed:
            self.touchpad.grab()
            self.grabbed = True
            log.info("Touchpad grabbed")
        elif not want and self.grabbed:
            self.touchpad.ungrab()
            self.grabbed = False
            log.info("Touchpad released")

    def type_key(self, name):
        combo = KEY_COMBOS[name]
        log.info("Key %s", name)
        for code in combo:
            self.keypad.write(e.EV_KEY, code, 1)
        self.keypad.syn()
        for code in reversed(combo):
            self.keypad.write(e.EV_KEY, code, 0)
        self.keypad.syn()

    def tap(self, code):
        self.keypad.write(e.EV_KEY, code, 1)
        self.keypad.syn()
        self.keypad.write(e.EV_KEY, code, 0)
        self.keypad.syn()

    def next_brightness(self):
        """Switch the light between full and half brightness."""
        if not self.backlight:
            return
        self.half_brightness = not self.half_brightness
        log.info("Brightness %s", "half" if self.half_brightness else "full")
        self.backlight.brightness(self.half_brightness)

    def turn_on(self):
        log.info("NumberPad on")
        if self.backlight:
            self.backlight.on()
            if self.half_brightness:
                self.backlight.brightness(half=True)
        # Keypad digit keys only type digits while NumLock is on; with it off
        # they are Home, Up, PgUp... So switch it on, and remember to undo it.
        numlock = self.numlock_on()
        if numlock is False:
            log.info("Switching NumLock on")
            self.tap(KEY_NUMLOCK)
            self.we_turned_numlock_on = True
        elif numlock is None:
            log.warning("Can't see the NumLock LED; leaving NumLock alone")

    def turn_off(self):
        log.info("NumberPad off")
        if self.backlight:
            self.backlight.off()
        if self.we_turned_numlock_on and self.numlock_on():
            log.info("Switching NumLock back off")
            self.tap(KEY_NUMLOCK)
        self.we_turned_numlock_on = False

    def numlock_on(self):
        """Is NumLock on? Read from our own keypad's LED in sysfs (world-readable).

        Returns None if the LED can't be found.
        """
        for led in glob.glob("/sys/class/leds/input*::numlock"):
            try:
                with open(os.path.join(led, "device", "name")) as f:
                    if f.read().strip() != self.keypad.name:
                        continue
                with open(os.path.join(led, "brightness")) as f:
                    return f.read().strip() != "0"
            except OSError:
                continue
        return None

    def shutdown(self):
        if self.gestures.enabled:
            self.turn_off()
        if self.grabbed:
            self.touchpad.ungrab()
        for dev in (self.keypad, self.pointer):
            if dev is not None:
                dev.close()
        self.touchpad.close()
        log.info("Stopped")

"""Decide what each touch means: a key tap, a corner-icon action, or normal
pointer use. This is the heart of the driver, and it is pure logic (no I/O),
so tests can feed it made-up frames.

The kernel reports the touchpad in *frames*: a batch of changes ending with a
SYN_REPORT event. driver.py turns each frame into a `Frame` and asks
`Gestures.frame()` what to do with it.

A *gesture* is everything from the first finger landing until the last one
lifts. While NumberPad is on, the real touchpad is grabbed (only we see its
events). For each gesture we hold its frames back until we know what it is:

  * finger lifts without moving         -> key tap: type the key, drop the frames
  * finger moves, a 2nd finger lands,
    or the pad is clicked                -> pointer use: replay the held-back frames
                                            to a virtual touchpad, then pass the rest through
  * finger held still on the top-right
    (NumberPad) icon                     -> toggle NumberPad on/off
  * tap on the top-left (calculator) icon -> next backlight brightness
  * slide from the top-left icon
    into the pad                         -> "Calculator" key

While NumberPad is off nothing is grabbed, so the desktop already sees every
event; we only watch for the long-press and the calculator swipe.
"""

import math
from dataclasses import dataclass
from enum import Enum
from typing import Optional

from .layout import Area, Layout, in_calc_icon, in_icon, key_at


@dataclass
class Frame:
    t: float          # time in seconds
    touching: bool    # is at least one finger down?
    x: int            # position of the first finger
    y: int
    fingers: int      # how many fingers are down
    button: bool      # is the touchpad physically clicked?


class Do(Enum):
    """What driver.py should do with the frame it just passed in."""
    NOTHING = "nothing"   # not grabbed: the desktop already got it
    HOLD = "hold"         # keep it back until we know what the gesture is
    FORWARD = "forward"   # send held-back frames and this one to the virtual touchpad
    DROP = "drop"         # throw away held-back frames and this one


# Values for Result.action
BRIGHTNESS = "brightness"   # step the backlight to its next brightness
CALCULATOR = "calculator"   # send the Calculator key


@dataclass
class Result:
    do: Do
    key: Optional[str] = None       # a key name to type
    toggled: Optional[bool] = None  # NumberPad was just switched on (True) or off (False)
    action: Optional[str] = None    # BRIGHTNESS or CALCULATOR


class _State(Enum):
    IDLE = "idle"          # no finger down
    PENDING = "pending"    # finger down, not decided yet
    SWIPE = "swipe"        # started on the calculator icon and moving: maybe a swipe
    POINTER = "pointer"    # decided: normal pointer use
    CONSUMED = "consumed"  # decided: used up by an icon action


class Gestures:
    def __init__(self, layout: Layout, area: Area, long_press: float = 1.0,
                 move_fraction: float = 0.03, swipe_fraction: float = 0.10):
        self.layout = layout
        self.area = area
        self.long_press = long_press
        width = area.max_x - area.min_x
        # How far a finger may drift and still count as a tap, and how far it
        # must travel for the calculator swipe: fractions of the pad's width,
        # so they work whatever the pad's units are.
        self.move_limit = move_fraction * width
        self.swipe_distance = swipe_fraction * width
        self.enabled = False
        self._state = _State.IDLE
        self._grabbed = False  # was the device grabbed when this gesture started?
        self._t0 = self._x0 = self._y0 = 0
        self._on_icon = False       # started on the NumberPad icon (top right)
        self._on_calc_icon = False  # started on the calculator icon (top left)

    # -- public -------------------------------------------------------------

    def frame(self, f: Frame) -> Result:
        if self._state == _State.IDLE:
            if not f.touching:
                # Between gestures driver.py keeps the grab in step with `enabled`.
                return Result(Do.FORWARD if self.enabled else Do.NOTHING)
            self._start(f)

        if self._state == _State.PENDING:
            return self._pending(f)
        if self._state == _State.SWIPE:
            return self._swipe(f)

        # The decision is made; carry it out until the last finger lifts.
        decided = self._state
        if not f.touching:
            self._state = _State.IDLE
        if decided == _State.POINTER:
            return Result(self._pass())
        return self._consume()

    def tick(self, now: float) -> Result:
        """Called when no frame arrived for a while: a still finger may send
        no events, but the long-press must still fire on time."""
        if self._state == _State.PENDING:
            toggled = self._check_long_press(now)
            if toggled is not None:
                return self._consume(toggled=toggled)
        return Result(Do.NOTHING)

    # -- internals ----------------------------------------------------------

    def _pass(self) -> Do:
        """Pointer-use frames: forward them if we hold the grab, else nothing to do."""
        return Do.FORWARD if self._grabbed else Do.NOTHING

    def _consume(self, **result) -> Result:
        """Frames of a gesture we used up: drop them if we hold the grab."""
        return Result(Do.DROP if self._grabbed else Do.NOTHING, **result)

    def _start(self, f: Frame):
        self._state = _State.PENDING
        self._grabbed = self.enabled
        self._t0, self._x0, self._y0 = f.t, f.x, f.y
        self._on_icon = in_icon(self.layout, self.area, f.x, f.y)
        self._on_calc_icon = in_calc_icon(self.layout, self.area, f.x, f.y)

    def _pending(self, f: Frame) -> Result:
        # A lifting frame carries no useful position, so only judge movement while touching.
        moved = f.touching and (abs(f.x - self._x0) > self.move_limit or
                                abs(f.y - self._y0) > self.move_limit)
        if f.fingers > 1 or f.button:
            return self._become_pointer(f)
        if moved:
            if self._on_calc_icon:
                self._state = _State.SWIPE
                return self._swipe(f)
            return self._become_pointer(f)

        if not f.touching:
            # Lifted without moving: a tap.
            self._state = _State.IDLE
            if not self._grabbed:
                return Result(Do.NOTHING)
            if self._on_calc_icon:
                return Result(Do.DROP, action=BRIGHTNESS)
            key = None if self._on_icon else key_at(self.layout, self.area, self._x0, self._y0)
            return Result(Do.DROP, key=key)

        toggled = self._check_long_press(f.t)
        if toggled is not None:
            return self._consume(toggled=toggled)
        return Result(Do.HOLD if self._grabbed else Do.NOTHING)

    def _swipe(self, f: Frame) -> Result:
        """Started on the calculator icon and moving. Fire once the finger has
        travelled far enough (in any direction) from where it landed."""
        if f.fingers > 1 or f.button:
            return self._become_pointer(f)
        if not f.touching:
            self._state = _State.IDLE     # lifted too early: no swipe, no key
            return self._consume()
        if math.hypot(f.x - self._x0, f.y - self._y0) >= self.swipe_distance:
            self._state = _State.CONSUMED
            return self._consume(action=CALCULATOR)
        return Result(Do.HOLD if self._grabbed else Do.NOTHING)

    def _become_pointer(self, f: Frame) -> Result:
        self._state = _State.POINTER if f.touching else _State.IDLE
        return Result(self._pass())

    def _check_long_press(self, now: float):
        if self._on_icon and now - self._t0 >= self.long_press:
            self.enabled = not self.enabled
            self._state = _State.CONSUMED
            return self.enabled
        return None

"""Where the keys are printed on the touchpad, and which key a point is on.

Everything here is plain arithmetic, no hardware, so it is easy to unit-test.

Coordinates are the touchpad's own absolute units (ABS_X / ABS_Y from evdev).
(min_x, min_y) is the top-left corner, (max_x, max_y) the bottom-right.
"""

from dataclasses import dataclass

# What is printed on the UX425QA / UM425QA NumberPad, row by row, top to bottom.
# Each entry is a key *name* (see keys.py for how names become key events).
# A key that spans two cells is simply listed twice.
#
# Grid and margins: these numbers come from the "up5401ea" layout of the
# asus-numberpad-driver project, which is the layout that project uses for
# touchpad 04F3:3134 (credited in the README).
UX425_KEYS = (
    ("7", "8", "9", "/", "backspace"),
    ("4", "5", "6", "*", "backspace"),
    ("1", "2", "3", "-", "%"),
    ("0", ".", "enter", "+", "="),
)


@dataclass(frozen=True)
class Layout:
    keys: tuple                # rows of key names, as above
    top_margin: int = 200      # touchpad units between the pad edge and the grid
    bottom_margin: int = 80
    left_margin: int = 200
    right_margin: int = 200
    icon_width: int = 250      # size of the NumberPad icon area, top-right corner
    icon_height: int = 250
    calc_icon_width: int = 400   # size of the calculator icon area, top-left corner
    calc_icon_height: int = 350  # (a little bigger than the printed icon, so it's easy to hit)

    @property
    def rows(self):
        return len(self.keys)

    @property
    def cols(self):
        return len(self.keys[0])


UX425 = Layout(keys=UX425_KEYS)


@dataclass(frozen=True)
class Area:
    """The touchpad's coordinate range, as reported by the kernel."""
    min_x: int
    max_x: int
    min_y: int
    max_y: int


def in_icon(layout: Layout, area: Area, x: int, y: int) -> bool:
    """Is (x, y) on the NumberPad icon in the top-right corner?"""
    return x >= area.max_x - layout.icon_width and y <= area.min_y + layout.icon_height


def in_calc_icon(layout: Layout, area: Area, x: int, y: int) -> bool:
    """Is (x, y) on the calculator icon in the top-left corner?"""
    return x <= area.min_x + layout.calc_icon_width and y <= area.min_y + layout.calc_icon_height


def key_at(layout: Layout, area: Area, x: int, y: int):
    """Return the key name under (x, y), or None if outside the key grid.

    The grid is the touchpad minus the margins, cut into equal cells.
    """
    left = area.min_x + layout.left_margin
    right = area.max_x - layout.right_margin
    top = area.min_y + layout.top_margin
    bottom = area.max_y - layout.bottom_margin

    if not (left <= x < right and top <= y < bottom):
        return None

    col = int((x - left) * layout.cols / (right - left))
    row = int((y - top) * layout.rows / (bottom - top))
    return layout.keys[row][col]

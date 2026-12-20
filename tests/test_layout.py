import unittest

from numberpad.keys import KEY_COMBOS
from numberpad.layout import UX425, Area, in_calc_icon, in_icon, key_at

# A made-up pad 0..1200 x 0..680 with simple margins, so cells are easy to compute.
from numberpad.layout import Layout

SIMPLE = Layout(keys=(("a", "b"), ("c", "d")), top_margin=0, bottom_margin=0,
                left_margin=0, right_margin=0, icon_width=100, icon_height=100,
                calc_icon_width=100, calc_icon_height=100)
SIMPLE_AREA = Area(min_x=0, max_x=1000, min_y=0, max_y=500)


class KeyAtTest(unittest.TestCase):
    def test_four_quadrants(self):
        self.assertEqual(key_at(SIMPLE, SIMPLE_AREA, 10, 10), "a")
        self.assertEqual(key_at(SIMPLE, SIMPLE_AREA, 990, 10), "b")
        self.assertEqual(key_at(SIMPLE, SIMPLE_AREA, 10, 490), "c")
        self.assertEqual(key_at(SIMPLE, SIMPLE_AREA, 990, 490), "d")

    def test_cell_boundary_belongs_to_next_cell(self):
        self.assertEqual(key_at(SIMPLE, SIMPLE_AREA, 499, 0), "a")
        self.assertEqual(key_at(SIMPLE, SIMPLE_AREA, 500, 0), "b")

    def test_outside_is_none(self):
        self.assertIsNone(key_at(SIMPLE, SIMPLE_AREA, 1000, 10))  # right edge is exclusive
        self.assertIsNone(key_at(SIMPLE, SIMPLE_AREA, -1, 10))

    def test_margins_are_dead_zones(self):
        area = Area(min_x=0, max_x=3000, min_y=0, max_y=2000)
        self.assertIsNone(key_at(UX425, area, 100, 1000))   # inside left margin
        self.assertIsNone(key_at(UX425, area, 1500, 100))   # inside top margin
        self.assertIsNone(key_at(UX425, area, 1500, 1950))  # inside bottom margin

    def test_ux425_corners(self):
        area = Area(min_x=0, max_x=3000, min_y=0, max_y=2000)
        self.assertEqual(key_at(UX425, area, 250, 250), "7")
        self.assertEqual(key_at(UX425, area, 2750, 250), "backspace")
        self.assertEqual(key_at(UX425, area, 250, 1900), "0")
        self.assertEqual(key_at(UX425, area, 2750, 1900), "=")

    def test_nonzero_minimum(self):
        area = Area(min_x=100, max_x=1100, min_y=50, max_y=550)
        self.assertEqual(key_at(SIMPLE, area, 110, 60), "a")
        self.assertIsNone(key_at(SIMPLE, area, 50, 60))

    def test_every_ux425_key_has_a_key_code(self):
        for row in UX425.keys:
            for name in row:
                self.assertIn(name, KEY_COMBOS)


class IconTest(unittest.TestCase):
    def test_top_right_corner_only(self):
        self.assertTrue(in_icon(SIMPLE, SIMPLE_AREA, 950, 50))
        self.assertFalse(in_icon(SIMPLE, SIMPLE_AREA, 850, 50))   # too far left
        self.assertFalse(in_icon(SIMPLE, SIMPLE_AREA, 950, 150))  # too low
        self.assertFalse(in_icon(SIMPLE, SIMPLE_AREA, 50, 50))    # top-left


class CalcIconTest(unittest.TestCase):
    def test_top_left_corner_only(self):
        self.assertTrue(in_calc_icon(SIMPLE, SIMPLE_AREA, 50, 50))
        self.assertFalse(in_calc_icon(SIMPLE, SIMPLE_AREA, 150, 50))
        self.assertFalse(in_calc_icon(SIMPLE, SIMPLE_AREA, 50, 150))
        self.assertFalse(in_calc_icon(SIMPLE, SIMPLE_AREA, 950, 50))


if __name__ == "__main__":
    unittest.main()

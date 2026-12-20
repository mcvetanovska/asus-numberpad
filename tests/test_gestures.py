import unittest

from numberpad.gestures import BRIGHTNESS, CALCULATOR, Do, Frame, Gestures
from numberpad.layout import Area, Layout

LAYOUT = Layout(keys=(("1", "2"), ("3", "4")), top_margin=0, bottom_margin=0,
                left_margin=0, right_margin=0, icon_width=100, icon_height=100,
                calc_icon_width=50, calc_icon_height=50)
AREA = Area(min_x=0, max_x=1000, min_y=0, max_y=500)   # move limit 30, swipe distance 100
ICON = (950, 50)
CALC_ICON = (20, 20)


def down(t, x, y, fingers=1, button=False):
    return Frame(t=t, touching=True, x=x, y=y, fingers=fingers, button=button)


def up(t, x=0, y=0):
    return Frame(t=t, touching=False, x=x, y=y, fingers=0, button=False)


class Base(unittest.TestCase):
    def setUp(self):
        self.g = Gestures(LAYOUT, AREA, long_press=1.0)

    def turn_on(self):
        self.g.frame(down(0.0, *ICON))
        r = self.g.frame(down(1.1, *ICON))
        self.assertEqual(r.toggled, True)
        self.g.frame(up(1.2))


class WhileOff(Base):
    def test_taps_do_nothing(self):
        self.assertEqual(self.g.frame(down(0.0, 100, 100)).do, Do.NOTHING)
        r = self.g.frame(up(0.1))
        self.assertEqual((r.do, r.key), (Do.NOTHING, None))

    def test_long_press_on_icon_turns_on(self):
        self.g.frame(down(0.0, *ICON))
        self.assertIsNone(self.g.frame(down(0.5, *ICON)).toggled)
        r = self.g.frame(down(1.0, *ICON))
        self.assertEqual((r.do, r.toggled), (Do.NOTHING, True))
        self.assertTrue(self.g.enabled)

    def test_long_press_fires_from_tick_without_new_frames(self):
        self.g.frame(down(0.0, *ICON))
        self.assertIsNone(self.g.tick(0.9).toggled)
        self.assertEqual(self.g.tick(1.0).toggled, True)

    def test_short_press_on_icon_does_nothing(self):
        self.g.frame(down(0.0, *ICON))
        self.g.frame(up(0.5))
        self.assertFalse(self.g.enabled)

    def test_long_press_elsewhere_does_nothing(self):
        self.g.frame(down(0.0, 100, 100))
        self.g.frame(down(2.0, 100, 100))
        self.assertFalse(self.g.enabled)

    def test_calculator_swipe_works_while_off(self):
        self.g.frame(down(0.0, *CALC_ICON))
        self.assertIsNone(self.g.frame(down(0.1, 60, 60)).action)
        r = self.g.frame(down(0.2, 200, 120))
        self.assertEqual((r.do, r.action), (Do.NOTHING, CALCULATOR))
        self.assertIsNone(self.g.frame(down(0.3, 400, 300)).action)  # fires once
        self.g.frame(up(0.4))

    def test_calculator_slide_straight_down_also_works(self):
        self.g.frame(down(0.0, *CALC_ICON))
        self.assertEqual(self.g.frame(down(0.1, 20, 130)).action, CALCULATOR)

    def test_tap_on_calculator_icon_does_nothing_while_off(self):
        self.g.frame(down(0.0, *CALC_ICON))
        self.assertIsNone(self.g.frame(up(0.1)).action)

    def test_sliding_onto_icon_does_not_toggle(self):
        self.g.frame(down(0.0, 500, 250))
        self.g.frame(down(0.1, *ICON))
        self.g.frame(down(2.0, *ICON))
        self.assertFalse(self.g.enabled)


class WhileOn(Base):
    def setUp(self):
        super().setUp()
        self.turn_on()

    def test_tap_types_key_and_drops_frames(self):
        self.assertEqual(self.g.frame(down(5.0, 100, 100)).do, Do.HOLD)
        r = self.g.frame(up(5.1))
        self.assertEqual((r.do, r.key), (Do.DROP, "1"))

    def test_small_wobble_is_still_a_tap(self):
        self.g.frame(down(5.0, 900, 400))
        self.g.frame(down(5.05, 920, 390))
        self.assertEqual(self.g.frame(up(5.1)).key, "4")

    def test_key_comes_from_where_the_finger_landed(self):
        self.g.frame(down(5.0, 480, 100))
        self.g.frame(down(5.05, 505, 100))   # drifts over the border, within limit
        self.assertEqual(self.g.frame(up(5.1)).key, "1")

    def test_moving_finger_is_pointer_use(self):
        self.assertEqual(self.g.frame(down(5.0, 100, 100)).do, Do.HOLD)
        self.assertEqual(self.g.frame(down(5.1, 300, 100)).do, Do.FORWARD)
        self.assertEqual(self.g.frame(down(5.2, 100, 100)).do, Do.FORWARD)  # stays pointer
        r = self.g.frame(up(5.3))
        self.assertEqual((r.do, r.key), (Do.FORWARD, None))

    def test_two_fingers_is_pointer_use(self):
        self.g.frame(down(5.0, 100, 100))
        self.assertEqual(self.g.frame(down(5.05, 100, 100, fingers=2)).do, Do.FORWARD)
        self.assertIsNone(self.g.frame(up(5.1)).key)

    def test_physical_click_is_pointer_use(self):
        self.g.frame(down(5.0, 100, 100))
        self.assertEqual(self.g.frame(down(5.05, 100, 100, button=True)).do, Do.FORWARD)

    def test_frames_between_gestures_are_forwarded(self):
        self.assertEqual(self.g.frame(up(5.0)).do, Do.FORWARD)

    def test_tap_on_icon_types_nothing(self):
        self.g.frame(down(5.0, *ICON))
        self.assertIsNone(self.g.frame(up(5.1)).key)

    def test_long_press_on_icon_turns_off_and_rest_of_touch_is_dropped(self):
        self.g.frame(down(5.0, *ICON))
        r = self.g.frame(down(6.0, *ICON))
        self.assertEqual((r.do, r.toggled), (Do.DROP, False))
        self.assertFalse(self.g.enabled)
        # The device is still grabbed until the finger lifts: keep dropping.
        self.assertEqual(self.g.frame(down(6.5, 500, 300)).do, Do.DROP)
        r = self.g.frame(up(6.6))
        self.assertEqual((r.do, r.key), (Do.DROP, None))
        # Next gesture: not grabbed any more.
        self.assertEqual(self.g.frame(down(7.0, 100, 100)).do, Do.NOTHING)

    def test_tap_on_calculator_icon_steps_brightness(self):
        self.assertEqual(self.g.frame(down(5.0, *CALC_ICON)).do, Do.HOLD)
        r = self.g.frame(up(5.1))
        self.assertEqual((r.do, r.key, r.action), (Do.DROP, None, BRIGHTNESS))

    def test_calculator_swipe_while_on_is_dropped(self):
        self.g.frame(down(5.0, *CALC_ICON))
        self.assertEqual(self.g.frame(down(5.1, 60, 60)).do, Do.HOLD)
        r = self.g.frame(down(5.2, 200, 120))
        self.assertEqual((r.do, r.action), (Do.DROP, CALCULATOR))
        self.assertEqual(self.g.frame(up(5.3)).do, Do.DROP)

    def test_short_slide_from_calculator_icon_does_nothing(self):
        self.g.frame(down(5.0, *CALC_ICON))
        self.g.frame(down(5.1, 60, 60))
        r = self.g.frame(up(5.2))
        self.assertEqual((r.do, r.key, r.action), (Do.DROP, None, None))

    def test_scrolling_from_calculator_icon_is_pointer_use(self):
        self.g.frame(down(5.0, *CALC_ICON))
        self.g.frame(down(5.1, 60, 60))
        self.assertEqual(self.g.frame(down(5.2, 60, 60, fingers=2)).do, Do.FORWARD)

    def test_tap_in_margin_types_nothing(self):
        g = Gestures(Layout(keys=(("1",),), top_margin=100), AREA)
        g.enabled = True
        g.frame(down(0.0, 500, 50))
        self.assertIsNone(g.frame(up(0.1)).key)


if __name__ == "__main__":
    unittest.main()

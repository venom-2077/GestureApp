"""Run: python -m unittest -v test_gesture_logic.py (no webcam required)."""
import math
import unittest
from types import SimpleNamespace
from gesture_logic import (OneEuro, PinchDetector, MouseGestureEngine,
                           AirPenGesture, cursor_from_hand, pinch_ratio,
                           thumb_scroll_direction)


def events(engine, lr, rr, t, p=(120, 140), frames=2):
    results = []
    for n in range(frames):
        results += [a.kind for a in engine.update(lr, rr, t+n*.017, p)]
    return results


class GestureLogicTests(unittest.TestCase):
    def test_pinch_hysteresis(self):
        p = PinchDetector()
        self.assertEqual([p.update(.20) for _ in range(7)].count('pressed'), 1)
        self.assertTrue(p.active)
        self.assertEqual(p.update(.9), 'held')
        self.assertEqual(p.update(.9), 'released')
        self.assertFalse(p.active)

    def test_noise_does_not_register(self):
        p = PinchDetector()
        for r in (.2, .85, .2, .85, .4, .9):
            self.assertEqual(p.update(r), 'idle')

    def test_single_click_is_immediate_on_release(self):
        m = MouseGestureEngine()
        self.assertEqual(events(m, .2, 1.4, 1), [])
        self.assertEqual(events(m, .9, 1.4, 1.1), ['click'])
        self.assertEqual(events(m, .9, 1.4, 1.6), [])

    def test_two_taps_are_two_events_not_three(self):
        m = MouseGestureEngine()
        events(m, .2, 1.4, 1)
        a = events(m, .9, 1.4, 1.07)
        events(m, .2, 1.4, 1.16)
        b = events(m, .9, 1.4, 1.23)
        self.assertEqual(a+b, ['click', 'second_click'])

    def test_three_taps_are_three_not_six_clicks(self):
        m = MouseGestureEngine()
        all_events = []
        for t in (1.0, 1.16, 1.32):
            all_events.extend(events(m, .2, 1.4, t))
            all_events.extend(events(m, .9, 1.4, t+.07))
        self.assertEqual(all_events, ['click', 'second_click', 'third_click'])

    def test_distant_clicks_are_not_grouped(self):
        m = MouseGestureEngine()
        events(m, .2, 1.4, 1, (10, 20))
        a = events(m, .9, 1.4, 1.05, (10, 20))
        events(m, .2, 1.4, 1.1, (500, 600))
        b = events(m, .9, 1.4, 1.2, (500, 600))
        self.assertEqual(a+b, ['click', 'click'])

    def test_drag_hold_then_release(self):
        m = MouseGestureEngine()
        events(m, .2, 1.3, 1)
        start = events(m, .20, 1.3, 1.51)
        release = events(m, .9, 1.3, 1.6)
        self.assertEqual(start+release, ['drag_start', 'drag_end'])

    def test_right_click(self):
        m = MouseGestureEngine()
        events(m, 1.2, .2, 1)
        self.assertEqual(events(m, 1.2, .85, 1.08), ['right_click'])

    def test_lost_hand_does_not_click_and_releases_drag(self):
        m = MouseGestureEngine()
        events(m, .2, 1.2, 1)
        self.assertEqual(m.stop(), [])
        self.assertEqual(events(m, 1.0, 1.2, 1.2), [])
        events(m, .2, 1.2, 2)
        events(m, .2, 1.2, 2.55)
        self.assertEqual([e.kind for e in m.stop()], ['drag_end'])

    def test_air_pen_toggle_no_hold_needed(self):
        p = AirPenGesture()
        self.assertEqual(p.update(.2), (False, False))
        self.assertEqual(p.update(.2), (True, False))
        self.assertEqual(p.update(.8), (False, False))
        self.assertEqual(p.update(.8), (False, True))
        self.assertEqual(p.update(.9), (False, True))
        p.update(.2)
        self.assertEqual(p.update(.2), (True, False))
        self.assertEqual(p.update(.8), (False, False))
        self.assertEqual(p.update(.8), (False, False))

    def test_air_pen_tracking_loss_no_reconnect_line(self):
        p = AirPenGesture()
        for x in [.2, .2, .85, .85]:
            p.update(x)
        self.assertTrue(p.ready)
        p.lost()
        self.assertTrue(p.pen_on)
        self.assertTrue(p.ready)

    def test_one_euro_filters_and_resets(self):
        f = OneEuro()
        self.assertEqual(f.update(100, 1), 100)
        self.assertGreater(f.update(200, 1.03), 100)
        self.assertLess(f.value, 200)
        f.reset()
        self.assertEqual(f.update(3, 2), 3)

    def test_palm_normalized_and_safe_border(self):
        pts = [SimpleNamespace(x=0., y=0.) for _ in range(21)]
        pts[5] = SimpleNamespace(x=.15, y=.5)
        pts[17] = SimpleNamespace(x=.65, y=.5)
        pts[6] = SimpleNamespace(x=.43, y=.5)
        pts[4] = pts[8] = SimpleNamespace(x=.3, y=.3)
        self.assertEqual(pinch_ratio(pts), 0)
        x, y = cursor_from_hand(pts, 1920, 1080)
        self.assertTrue(100 < x < 1900)
        self.assertTrue(100 < y < 1000)
        pts[6] = SimpleNamespace(x=0, y=0)
        self.assertEqual(cursor_from_hand(pts, 1920, 1080), (8, 8))

    def test_scroll_does_not_trigger_open_fingers(self):
        pts = [SimpleNamespace(x=.5, y=.5) for _ in range(21)]
        pts[5] = SimpleNamespace(x=.3, y=.6)
        pts[17] = SimpleNamespace(x=.7, y=.6)
        pts[8] = SimpleNamespace(x=.4, y=.1)
        pts[6] = SimpleNamespace(x=.4, y=.4)
        self.assertEqual(thumb_scroll_direction(pts), 0)


if __name__ == '__main__':
    unittest.main()

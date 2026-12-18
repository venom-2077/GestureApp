"""Regression tests for GestureFlow v4 click, right-click, scroll and zoom.
No camera, OS mouse, or GUI required.
"""
import unittest
from types import SimpleNamespace
from gesture_logic import (MouseGestureEngine, ThumbScrollRepeater,
                           TwoFingerScrollEngine, ZoomGestureEngine,
                           is_two_finger_scroll_pose, is_zoom_point_pose)
from feature_modules import clean_settings


def hand_pose(index=True, middle=False, shift_x=0., shift_y=0.):
    p = [SimpleNamespace(x=.5+shift_x, y=.55+shift_y) for _ in range(21)]
    def point(i, x, y):
        p[i] = SimpleNamespace(x=x+shift_x, y=y+shift_y)
    point(0, .5, .73)
    point(2, .36, .62)
    point(4, .28, .45)
    for mcp,pip,tip,x in ((5,6,8,.4),(9,10,12,.5),(13,14,16,.57),(17,18,20,.65)):
        point(mcp,x,.58)
        point(pip,x,.48)
        extend = (index if tip == 8 else middle if tip == 12 else False)
        point(tip,x,.26 if extend else .52)
    return p


def twice(engine, left, right, at, pos=(300, 250), ring=None):
    output=[]
    for i in range(2):
        output.extend(a.kind for a in engine.update(left,right,at+i*.017,pos,ring))
    return output


class OptimizedTests(unittest.TestCase):
    def test_ring_pinch_is_one_double_click(self):
        g=MouseGestureEngine()
        self.assertEqual(twice(g,1.2,.88,1,ring=.17),[])
        self.assertEqual(twice(g,1.2,.95,1.1,ring=.82),['double_click'])
        self.assertEqual(twice(g,1.2,.95,1.25,ring=.82),[])

    def test_right_pinch_no_accidental_double(self):
        g=MouseGestureEngine()
        twice(g,1.2,.21,1,ring=.8)
        self.assertEqual(twice(g,1.2,.85,1.1,ring=.9),['right_click'])

    def test_ambiguous_near_simultaneous_pinches_do_not_click(self):
        g=MouseGestureEngine()
        self.assertEqual(twice(g,.20,.24,1,ring=.26),[])
        self.assertEqual(twice(g,.85,.90,1.1,ring=.99),[])

    def test_double_tap_reuses_first_exact_position(self):
        g=MouseGestureEngine()
        twice(g,.2,1.4,1,pos=(400,300))
        first=g.update(.9,1.4,1.12,(400,300)) + g.update(.9,1.4,1.14,(400,300))
        twice(g,.2,1.4,1.22,pos=(422,302))
        second=g.update(.9,1.4,1.3,(422,302)) + g.update(.9,1.4,1.32,(422,302))
        self.assertEqual([a.kind for a in first+second], ['click','second_click'])
        self.assertEqual(first[0].pos,second[0].pos)

    def test_fist_thumb_repeater_is_rate_limited(self):
        s=ThumbScrollRepeater(confirm_frames=3,interval=.17)
        self.assertEqual([s.update(1,x) for x in (0,.03,.06,.08,.12,.2,.24)], [0,0,1,0,0,0,1])
        self.assertTrue(s.active)
        self.assertEqual(s.update(0,.3),0)
        self.assertFalse(s.active)

    def test_two_finger_pose_and_scroll_motion(self):
        s=TwoFingerScrollEngine()
        p=hand_pose(middle=True)
        self.assertTrue(is_two_finger_scroll_pose(p))
        self.assertEqual(s.update(p,1),(True,0))
        self.assertEqual(s.update(p,1.25),(True,0))
        active, steps=s.update(hand_pose(middle=True,shift_y=-.08),1.30)
        self.assertTrue(active)
        self.assertGreater(steps,0)
        self.assertEqual(s.update(hand_pose(middle=True,shift_y=-.08),1.36)[1],0)
        self.assertEqual(s.update(hand_pose(middle=True,shift_y=.02),1.4)[1] < 0,True)

    def test_two_finger_gesture_does_not_trigger_with_one_finger(self):
        s=TwoFingerScrollEngine()
        self.assertFalse(is_two_finger_scroll_pose(hand_pose()))
        self.assertEqual(s.update(hand_pose(),1),(False,0))

    def test_zoom_requires_deliberate_pose(self):
        z=ZoomGestureEngine()
        self.assertTrue(is_zoom_point_pose(hand_pose()))
        self.assertFalse(is_zoom_point_pose(hand_pose(middle=True)))
        self.assertEqual(z.update(hand_pose(middle=True),hand_pose(shift_x=.2),1),0)
        self.assertFalse(z.active)

    def test_zoom_requires_dwell_and_motion_and_resets(self):
        z=ZoomGestureEngine(step=.045)
        a=hand_pose()
        b=hand_pose(shift_x=.28)
        self.assertEqual(z.update(a,b,1.0),0)
        self.assertEqual(z.update(a,b,1.1),0)
        self.assertEqual(z.update(a,b,1.25),0)
        self.assertTrue(z.active)
        self.assertEqual(z.update(a,b,1.30),0)
        new_b=hand_pose(shift_x=.42)
        emitted=[]
        for t in (1.33,1.37,1.41,1.45):
            emitted.append(z.update(a,new_b,t))
        self.assertIn(1,emitted)
        # Steady hands don't endlessly zoom.
        self.assertEqual(z.update(a,new_b,1.51),0)
        z.update(hand_pose(middle=True),b,1.55)
        self.assertFalse(z.active)

    def test_zoom_inward_motion(self):
        z=ZoomGestureEngine(step=.04)
        a=hand_pose(); b=hand_pose(shift_x=.38)
        for t in (1,1.1,1.26):z.update(a,b,t)
        backwards=hand_pose(shift_x=.18)
        self.assertIn(-1,[z.update(a,backwards,t) for t in (1.3,1.35,1.4,1.5)])

    def test_new_settings_sanitized_and_migrated(self):
        old=clean_settings({'scroll_amount':4})
        self.assertEqual(old['zoom_sensitivity'],.055)
        self.assertTrue(old['two_finger_scroll'])
        new=clean_settings({'zoom_sensitivity': .2,'two_finger_scroll':False})
        self.assertEqual(new['zoom_sensitivity'],.12)
        self.assertFalse(new['two_finger_scroll'])

if __name__=='__main__': unittest.main()

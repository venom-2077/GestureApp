"""Run: python -m unittest -v test_gesture_logic.py test_features.py (no webcam required)."""
import math
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from feature_modules import (SettingsStore, clean_settings, pose_vector, pose_distance,
    match_custom_pose, calibrated_pinch_threshold, classify_stroke, distance_point_segment,
    static_gesture_name)


class FeatureTests(unittest.TestCase):
    def test_store_defaults_profiles_and_reload(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'settings.json'
            s = SettingsStore(path)
            self.assertEqual(s.current()['sensitivity'], .44)
            s.create_profile('Competition', {'sensitivity':.57, 'reach':.69})
            r = SettingsStore(path)
            self.assertEqual(r.profile_name, 'Competition')
            self.assertEqual(r.current()['sensitivity'], .57)
            r.select('Default')
            self.assertEqual(r.current()['sensitivity'], .44)

    def test_invalid_settings_are_sanitized(self):
        cfg=clean_settings({'sensitivity':99,'reach':float('nan'),
                            'gesture_mappings':{'Open palm':'DO EVIL'},
                            'hand_choice':'Wrong', 'scroll_amount':'nan'})
        self.assertEqual(cfg['sensitivity'],.67)
        self.assertEqual(cfg['reach'],.78)
        self.assertEqual(cfg['gesture_mappings']['Open palm'],'None')
        self.assertEqual(cfg['hand_choice'],'Any')
        self.assertEqual(cfg['scroll_amount'],3)

    def test_calibration_good_and_bad_samples(self):
        self.assertAlmostEqual(calibrated_pinch_threshold([1.0]*10,[.2]*10), .536)
        with self.assertRaises(ValueError):
            calibrated_pinch_threshold([.25]*10,[.2]*10)
        with self.assertRaises(ValueError):
            calibrated_pinch_threshold([1.0]*2,[.1]*2)

    def test_pose_translation_invariant(self):
        points=[SimpleNamespace(x=.2+(i%5)*.03,y=.4+(i//5)*.03) for i in range(21)]
        points[0]=SimpleNamespace(x=.20,y=.65)
        points[5]=SimpleNamespace(x=.20,y=.47)
        points[17]=SimpleNamespace(x=.40,y=.48)
        points[9]=SimpleNamespace(x=.3,y=.40)
        a=pose_vector(points)
        translated=[SimpleNamespace(x=p.x+.1,y=p.y-.1) for p in points]
        b=pose_vector(translated)
        self.assertLess(pose_distance(a,b),1e-3)
        name, conf = match_custom_pose(points, {'My Pose':{'samples':[a,a,a], 'action':'Screenshot'}})
        self.assertEqual(name,'My Pose')
        self.assertGreater(conf,.99)

    def test_pose_requires_three_training_samples(self):
        points=[SimpleNamespace(x=.05*(i%6),y=.05*(i//6)) for i in range(21)]
        vec=pose_vector(points)
        self.assertEqual(match_custom_pose(points,{'Demo':{'samples':[vec,vec]}})[0],None)

    def test_segment_distance(self):
        self.assertAlmostEqual(distance_point_segment(2,3,0,0,4,0),3.0)
        self.assertAlmostEqual(distance_point_segment(10,0,0,0,4,0),6.0)

    def test_smart_shape_line(self):
        pts=[(float(x), 50.+.1*x) for x in range(0,110,5)]
        self.assertEqual(classify_stroke(pts),'Line')

    def test_smart_shape_ellipse(self):
        pts=[(150+80*math.cos(t*2*math.pi/80), 150+55*math.sin(t*2*math.pi/80))
             for t in range(81)]
        self.assertEqual(classify_stroke(pts),'Ellipse')

    def test_smart_shape_rectangle(self):
        pts=[]
        for x in range(20,201,5): pts.append((x,20))
        for y in range(20,121,5): pts.append((200,y))
        for x in range(200,19,-5): pts.append((x,120))
        for y in range(120,19,-5): pts.append((20,y))
        self.assertEqual(classify_stroke(pts),'Rectangle')

    def test_random_scribble_unchanged(self):
        pts=[(100+math.sin(t/2)*t,100+math.cos(t/3)*t/2) for t in range(1,70)]
        self.assertIsNone(classify_stroke(pts))

if __name__=='__main__':
    unittest.main()

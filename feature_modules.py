"""GestureFlow optional features: persistent profiles, safe actions, pose matching.
No webcam, tkinter or PyAutoGUI dependency at import time: unit-test friendly.
"""
from __future__ import annotations
import json
import math
import os
import tempfile
from pathlib import Path
from statistics import median

ALLOWED_ACTIONS = (
    'None', 'Screenshot', 'Copy', 'Paste', 'Select All', 'Undo', 'Redo',
    'Switch Window', 'Show Desktop', 'File Explorer', 'Windows Keyboard',
    'Volume Up', 'Volume Down', 'Mute', 'Media Play/Pause',
    'Next Track', 'Previous Track', 'Next Slide', 'Previous Slide',
    'Start Slideshow', 'Exit Slideshow', 'Zoom In', 'Zoom Out'
)
STATIC_GESTURES = ('Peace sign', 'Three fingers', 'Open palm')
DEFAULTS = {
    'sensitivity': 0.44, 'reach': 0.78, 'smoothing': 1.65,
    'scroll_amount': 3, 'zoom_sensitivity': .055, 'two_finger_scroll': True, 'hand_choice': 'Any',
    'precision': False, 'freeze': False, 'auto_click': False,
    'horizontal_scroll': False, 'gesture_shortcuts_enabled': False,
    'gesture_mappings': {'Peace sign': 'None', 'Three fingers': 'None', 'Open palm': 'None'},
    'custom_gestures': {},
    'draw_lift_middle': False,
    'voice_language': 'en-US',
}


def app_data_path():
    root = os.environ.get('APPDATA')
    if root:
        return Path(root) / 'GestureFlowPro'
    return Path.home() / '.gestureflow_pro'


class SettingsStore:
    """Persist named profiles in a user-specific writable directory."""
    def __init__(self, path=None):
        self.path = Path(path) if path else app_data_path() / 'settings.json'
        self.profile_name = 'Default'
        self.profiles = {'Default': dict(DEFAULTS)}
        self.load()

    def load(self):
        try:
            data = json.loads(self.path.read_text(encoding='utf-8'))
            p = data.get('profiles', {})
            if not isinstance(p, dict):
                return
            cleaned = {}
            for key, settings in p.items():
                if isinstance(key, str) and 1 <= len(key) <= 45 and isinstance(settings, dict):
                    cleaned[key] = clean_settings(settings)
            if cleaned:
                self.profiles = cleaned
                selected = data.get('current', 'Default')
                self.profile_name = selected if selected in cleaned else next(iter(cleaned))
        except (OSError, ValueError, TypeError, UnicodeError):
            pass

    def current(self):
        return dict(self.profiles[self.profile_name])

    def set_current(self, settings):
        self.profiles[self.profile_name] = clean_settings(settings)
        self.save()

    def create_profile(self, name, settings):
        name = name.strip()
        if not name or len(name) > 45 or any(c in name for c in '\\/:*?"<>|'):
            raise ValueError('Profile name must contain 1–45 safe characters')
        self.profiles[name] = clean_settings(settings)
        self.profile_name = name
        self.save()

    def select(self, name):
        if name not in self.profiles:
            raise KeyError(name)
        self.profile_name = name
        self.save()

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps({'version': 2, 'current': self.profile_name,
                              'profiles': self.profiles}, indent=2, ensure_ascii=False)
        # Avoid corrupting settings on interrupted writes.
        fd, tmp = tempfile.mkstemp(prefix='settings-', suffix='.tmp', dir=self.path.parent)
        try:
            with os.fdopen(fd, 'w', encoding='utf-8') as file:
                file.write(payload)
            os.replace(tmp, self.path)
        finally:
            if os.path.exists(tmp):
                os.unlink(tmp)


def clean_settings(src):
    out = dict(DEFAULTS)
    for key in ('sensitivity', 'reach', 'smoothing', 'zoom_sensitivity'):
        try:
            lo, hi = {'sensitivity': (.2, .67), 'reach': (.60, .95), 'smoothing': (.7, 4), 'zoom_sensitivity': (.025, .12)}[key]
            x = float(src.get(key, out[key]))
            if math.isfinite(x):
                out[key] = max(lo, min(hi, x))
        except (ValueError, TypeError):
            pass
    try:
        out['scroll_amount'] = max(1, min(8, int(src.get('scroll_amount', 3))))
    except (ValueError, TypeError):
        pass
    if src.get('hand_choice') in ('Any', 'Left', 'Right'):
        out['hand_choice'] = src['hand_choice']
    for key in ('precision','freeze','auto_click','horizontal_scroll',
                'gesture_shortcuts_enabled','draw_lift_middle'):
        out[key] = src.get(key) is True
    out['two_finger_scroll'] = src.get('two_finger_scroll', True) is True
    if src.get('voice_language') in ('en-US', 'ar-EG', 'offline-en'):
        out['voice_language'] = src['voice_language']
    mapping = src.get('gesture_mappings')
    if isinstance(mapping, dict):
        out['gesture_mappings'] = {g: (mapping.get(g, 'None') if mapping.get(g) in ALLOWED_ACTIONS else 'None')
                                   for g in STATIC_GESTURES}
    customs = src.get('custom_gestures')
    if isinstance(customs, dict):
        valid = {}
        for name, item in list(customs.items())[:8]:
            if (isinstance(name, str) and len(name) <= 30 and isinstance(item, dict)
                and item.get('action') in ALLOWED_ACTIONS and
                isinstance(item.get('samples'), list)):
                samples = [s for s in item['samples'][:10] if valid_pose(s)]
                if samples:
                    valid[name] = {'samples': samples, 'action': item['action']}
        out['custom_gestures'] = valid
    return out


def valid_pose(pose):
    return (isinstance(pose, list) and len(pose) == 42
            and all(isinstance(x, (int, float)) and math.isfinite(x) and abs(x) < 20 for x in pose))


def pose_vector(points):
    """Wrist-anchored, palm-width-normalized, orientation-corrected pose vector."""
    if len(points) != 21:
        raise ValueError('Expected 21 MediaPipe landmarks')
    base = points[0]
    width = max(math.hypot(points[5].x-points[17].x, points[5].y-points[17].y), .03)
    mx, my = points[9].x-base.x, points[9].y-base.y
    length = max(math.hypot(mx, my), 1e-6)
    # Rotate wrist->middle MCP to upward vertical, while retaining finger flexion.
    ux, uy = mx/length, my/length
    vals = []
    for p in points:
        dx, dy = (p.x-base.x)/width, (p.y-base.y)/width
        vals.extend((round(dx*uy-dy*ux, 4), round(dx*ux+dy*uy, 4)))
    return vals


def pose_distance(a, b):
    if not valid_pose(a) or not valid_pose(b):
        return float('inf')
    return math.sqrt(sum((x-y)**2 for x, y in zip(a, b)) / 21)


def match_custom_pose(points, custom_gestures, threshold=0.21):
    """Simple exemplar matching: user-trained *static* poses, not learned motion gestures."""
    if not custom_gestures:
        return None, 0.0
    vector = pose_vector(points)
    best, score = None, 0.0
    for name, entry in custom_gestures.items():
        samples = entry.get('samples', [])
        if len(samples) < 3:
            continue
        d = min(pose_distance(vector, p) for p in samples)
        if d <= threshold and 1-d/threshold > score:
            best, score = name, 1-d/threshold
    return best, score


def fingers_up(points):
    # Normalized knuckle-tip distances are less orientation-dependent than raw y.
    width = max(math.hypot(points[5].x-points[17].x, points[5].y-points[17].y), .03)
    outcome=[]
    for tip, pip, mcp in ((8,6,5),(12,10,9),(16,14,13),(20,18,17)):
        a = math.hypot(points[tip].x-points[mcp].x, points[tip].y-points[mcp].y)
        b = math.hypot(points[pip].x-points[mcp].x, points[pip].y-points[mcp].y)
        outcome.append(a > b * 1.34 and a/width > .45)
    return outcome


def static_gesture_name(points):
    i,m,r,p = fingers_up(points)
    if i and m and not r and not p: return 'Peace sign'
    if i and m and r and not p: return 'Three fingers'
    if i and m and r and p: return 'Open palm'
    return None


def calibrated_pinch_threshold(open_readings, closed_readings):
    """Start threshold between a real open-hand separation and a real pinch."""
    if len(open_readings) < 5 or len(closed_readings) < 5:
        raise ValueError('Not enough visible-hand samples; try again with good lighting')
    op, cl = median(open_readings), median(closed_readings)
    if op - cl < .18:
        raise ValueError('Pinch and open hand were too similar; repeat calibration')
    return round(max(.25, min(.67, cl + .42*(op-cl))), 3)


def distance_point_segment(px, py, ax, ay, bx, by):
    dx, dy = bx-ax, by-ay
    den = dx*dx+dy*dy
    t = 0.0 if den < 1e-12 else max(0., min(1., ((px-ax)*dx+(py-ay)*dy)/den))
    return math.hypot(px-(ax+t*dx), py-(ay+t*dy))


def classify_stroke(points):
    """Conservative geometric shape detector: line, ellipse, rectangle or freehand.

    Only proposes a shape when there are enough points and geometry fits.
    """
    if len(points) < 7:
        return None
    first, last = points[0], points[-1]
    xs=[p[0] for p in points]; ys=[p[1] for p in points]
    width, height=max(xs)-min(xs), max(ys)-min(ys)
    diag=math.hypot(width,height)
    if diag < 25: return None
    length=sum(math.dist(a,b) for a,b in zip(points,points[1:]))
    if length < 20: return None
    start_end=math.dist(first,last)
    # Very straight open stroke: maximum perpendicular deviation from endpoint chord.
    if start_end > diag*.68:
        dev=max(distance_point_segment(x,y,*first,*last) for x,y in points)
        if dev < diag*.06 and length/start_end < 1.13:
            return 'Line'
    # Closed contours: ellipse or rectangle. Use radial variance and edge proximity.
    if start_end > diag*.23 or width < 20 or height < 20:
        return None
    cx,cy=(min(xs)+max(xs))/2,(min(ys)+max(ys))/2
    radial=[math.hypot((x-cx)/(width/2),(y-cy)/(height/2)) for x,y in points]
    radial_error=sum(abs(v-1) for v in radial)/len(radial)
    borders=[min(abs(x-min(xs))/width, abs(x-max(xs))/width,
                 abs(y-min(ys))/height, abs(y-max(ys))/height) for x,y in points]
    if sum(v < .04 for v in borders) / len(borders) > .78 and length > 1.8*diag:
        return 'Rectangle'
    if radial_error < .19 and length > 1.8*diag:
        return 'Ellipse'
    return None

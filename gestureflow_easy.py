"""GestureFlow Pro — Phase 1 (mouse) + Phase 2 (Air Pen) desktop edition.

Python 3.12 on Windows. Install packages with install.bat and launch with START.bat.
"""
from __future__ import annotations
import io
import math
import queue
import threading
import time
from pathlib import Path
import tkinter as tk
from tkinter import messagebox, ttk

import cv2
import pyautogui
from PIL import Image, ImageTk
import mediapipe as mp

from drawing_board import DrawingBoard
from feature_modules import (SettingsStore, pose_vector, static_gesture_name,
                             match_custom_pose, ALLOWED_ACTIONS)
from ui_extensions import ExtraUI
from system_actions import ContinuousVoiceListener
from gesture_logic import (OneEuro, MouseGestureEngine, AirPenGesture,
                           clamp, cursor_from_hand, pinch_ratio, thumb_scroll_direction,
                           TwoFingerScrollEngine, ThumbScrollRepeater, ZoomGestureEngine,
                           select_tracking_hands)

try:
    mp_hands = mp.solutions.hands
    mp_draw = mp.solutions.drawing_utils
except AttributeError as exc:
    raise SystemExit('MediaPipe Hands requires mediapipe==0.10.21. Run install.bat.') from exc

pyautogui.FAILSAFE = True
pyautogui.PAUSE = 0
BG = '#0b1020'
PANEL = '#141c31'
CARD = '#1d2940'
TEXT = '#f5f7ff'
MUTED = '#afbed5'
CYAN = '#50dbff'
GREEN = '#57e5a3'
RED = '#ff7b89'
ASSETS = Path(__file__).resolve().parent / 'assets'


def global_escape_pressed():
    """Windows emergency stop works even when the Tk window is unfocused."""
    try:
        import ctypes
        return bool(ctypes.windll.user32.GetAsyncKeyState(0x1B) & 0x8000)
    except (AttributeError, OSError):
        return False


class GestureFlowApp(ExtraUI):
    def __init__(self):
        self.root = tk.Tk()
        self.root.title('Gesture App — Final Competition Edition')
        try:
            self.root.iconbitmap(str(ASSETS / 'GestureApp.ico'))
        except tk.TclError:
            pass
        self.brand_icon = ImageTk.PhotoImage(Image.open(ASSETS / 'logo.png').resize((52, 52), Image.Resampling.LANCZOS))
        self.root.iconphoto(True, self.brand_icon)
        self.root.geometry('1240x835')
        self.root.minsize(970, 740)
        self.root.configure(bg=BG)
        self.root.protocol('WM_DELETE_WINDOW', self.close)
        self.root.bind('<Escape>', lambda _: self.emergency_stop())
        self.root.bind('<space>', lambda _: self.toggle_enabled())
        self.root.bind('<KeyPress-m>', lambda _: self.set_mode('Mouse'))
        self.root.bind('<KeyPress-d>', lambda _: self.set_mode('Draw'))
        self.root.bind('<KeyPress-f>', lambda _: self.toggle_freeze())
        self.root.bind('<KeyPress-p>', lambda _: self.toggle_precision())
        self.root.bind('<F11>', lambda _: self.root.attributes('-fullscreen',
                              not self.root.attributes('-fullscreen')))

        self.settings_store = SettingsStore()
        cfg = self.settings_store.current()
        self.lock = threading.RLock()
        self.stopping = threading.Event()
        self.worker = None
        self.camera_running = False
        self.enabled = False
        self.mode = 'Mouse'
        self.reset_needed = True
        self.sensitivity = cfg['sensitivity']
        self.reach = cfg['reach']
        self.smoothing = cfg['smoothing']
        self.scroll_amount = cfg['scroll_amount']
        self.zoom_sensitivity = cfg['zoom_sensitivity']
        self.two_finger_scroll = cfg['two_finger_scroll']
        self.precision = cfg['precision']
        self.freeze = cfg['freeze']
        self.horizontal_scroll = cfg['horizontal_scroll']
        self.auto_click = cfg['auto_click']
        self.hand_choice = cfg['hand_choice']
        self.gesture_shortcuts_enabled = cfg['gesture_shortcuts_enabled']
        self.gesture_mappings = cfg['gesture_mappings']
        self.custom_gestures = cfg['custom_gestures']
        self.draw_lift_middle = cfg['draw_lift_middle']
        self.voice_language = cfg['voice_language']
        self.voice_listener = ContinuousVoiceListener()
        self.voice_enabled = False
        self._ui_escape_previous = False
        self._voice_session = 0
        self.latest_pose = None
        self.calibration_phase = None
        self.calibration_samples = {'open': [], 'closed': []}
        self._save_after = None
        self.board_visible = False
        self.board = None
        self.keyboard = None
        self.feed = queue.Queue(maxsize=1)
        self.board_feed = queue.Queue(maxsize=20)
        self.messages = queue.Queue(maxsize=80)
        self.photo = None
        self.hit_count = 0
        self.fps = 0.0
        self.camera_index = 0
        self.hand_var = tk.StringVar(value=self.hand_choice)
        self.shortcuts_var = tk.BooleanVar(value=self.gesture_shortcuts_enabled)
        self.draw_lift_var = tk.BooleanVar(value=self.draw_lift_middle)
        self.voice_language_var = tk.StringVar(value=self.voice_language)
        self.profile_var = tk.StringVar(value=self.settings_store.profile_name)
        self.make_ui()
        self.root.after(35, self.update_ui)

    def label(self, parent, text, size=11, bold=False, color=TEXT, **kw):
        return tk.Label(parent, text=text, font=('Segoe UI', size, 'bold' if bold else 'normal'),
                        fg=color, bg=parent.cget('bg'), **kw)

    def button(self, parent, text, callback, accent=False):
        return tk.Button(parent, text=text, command=callback, cursor='hand2',
                         bg=CYAN if accent else CARD, fg=BG if accent else TEXT,
                         activebackground=GREEN if accent else '#334765',
                         activeforeground=BG if accent else TEXT, relief='flat', bd=0,
                         font=('Segoe UI', 10, 'bold'), pady=11, padx=9)

    def make_ui(self):
        header = tk.Frame(self.root, bg=BG, padx=22, pady=14)
        header.pack(fill='x')
        tk.Label(header, image=self.brand_icon, bg=BG, bd=0).pack(side='left', padx=(0, 12))
        brand = tk.Frame(header, bg=BG)
        brand.pack(side='left')
        self.label(brand, 'GESTURE APP', 22, True).pack(anchor='w')
        self.label(brand, 'FINAL EDITION  /  TOUCHLESS CONTROL', 9, color=CYAN).pack(anchor='w')
        self.label(header, 'BIG HERO ACADEMY  •  COMPETITION', 10, color=MUTED).pack(side='right')

        area = tk.Frame(self.root, bg=BG, padx=19)
        area.pack(fill='both', expand=True)
        main = tk.Frame(area, bg=PANEL, padx=14, pady=13)
        main.pack(side='left', fill='both', expand=True, padx=(0, 12))
        self.label(main, 'LIVE CAMERA / GESTURE STATUS', 12, True).pack(anchor='w', pady=(0, 8))
        self.preview = tk.Label(main, bg='#050915', fg=MUTED,
                                font=('Segoe UI', 18), text='START CAMERA to begin')
        self.preview.pack(fill='both', expand=True)
        self.status_label = self.label(main, 'Camera is off', 12, True, MUTED)
        self.status_label.pack(anchor='w', pady=(11, 2))
        self.feedback_label = self.label(main, 'Move: index finger  |  Click: pinch', 11, color=CYAN)
        self.feedback_label.pack(anchor='w')
        self.stats_label = self.label(main, 'FPS --  |  Tracking --', 10, color=MUTED)
        self.stats_label.pack(anchor='w', pady=(3, 0))

        # Sidebar scrolls on small laptop screens; no settings are hidden below the fold.
        sidebar = tk.Frame(area, bg=PANEL, width=365)
        sidebar.pack(side='right', fill='y')
        sidebar.pack_propagate(False)
        side_canvas = tk.Canvas(sidebar, bg=PANEL, highlightthickness=0, bd=0)
        side_scroll = tk.Scrollbar(sidebar, orient='vertical', command=side_canvas.yview)
        side_canvas.configure(yscrollcommand=side_scroll.set)
        side_scroll.pack(side='right', fill='y')
        side_canvas.pack(side='left', fill='both', expand=True)
        settings = tk.Frame(side_canvas, bg=PANEL, padx=17, pady=13)
        side_window = side_canvas.create_window((0, 0), window=settings, anchor='nw')
        settings.bind('<Configure>', lambda _: side_canvas.configure(scrollregion=side_canvas.bbox('all')))
        side_canvas.bind('<Configure>', lambda evt: side_canvas.itemconfigure(side_window, width=evt.width))
        def wheel(evt):
            side_canvas.yview_scroll(int(-evt.delta / 120), 'units')
        side_canvas.bind('<Enter>', lambda _: side_canvas.bind_all('<MouseWheel>', wheel))
        side_canvas.bind('<Leave>', lambda _: side_canvas.unbind_all('<MouseWheel>'))
        self.label(settings, '1  CAMERA + SAFETY', 12, True, CYAN).pack(anchor='w', pady=(0, 8))
        row = tk.Frame(settings, bg=PANEL)
        row.pack(fill='x')
        self.camera_button = self.button(row, 'START CAMERA', self.toggle_camera, True)
        self.camera_button.pack(side='left', fill='x', expand=True, padx=(0, 4))
        self.enable_button = self.button(row, 'ENABLE', self.toggle_enabled)
        self.enable_button.pack(side='left', fill='x', expand=True)
        self.label(settings, 'EMERGENCY STOP: ESC (works system-wide on Windows)',
                   9, color=RED).pack(anchor='w', pady=(7, 14))

        self.label(settings, '2  MODE', 12, True, CYAN).pack(anchor='w', pady=(0, 7))
        row = tk.Frame(settings, bg=PANEL)
        row.pack(fill='x')
        self.mouse_button = self.button(row, 'MOUSE [M]', lambda: self.set_mode('Mouse'), True)
        self.mouse_button.pack(side='left', expand=True, fill='x', padx=(0, 4))
        self.draw_button = self.button(row, 'AIR DRAW [D]', lambda: self.set_mode('Draw'))
        self.draw_button.pack(side='left', expand=True, fill='x')
        self.mode_hint = self.label(settings, 'Pinch index: click/drag  |  Pinch middle: right-click',
                                    9, color=GREEN, wraplength=315, justify='left')
        self.mode_hint.pack(anchor='w', pady=(7, 12))

        self.label(settings, '3  TUNING', 12, True, CYAN).pack(anchor='w', pady=(0, 7))
        self.sensitivity_var = tk.DoubleVar(value=self.sensitivity)
        self.reach_var = tk.IntVar(value=int(self.reach * 100))
        self.smoothing_var = tk.DoubleVar(value=self.smoothing)
        self.scroll_var = tk.IntVar(value=self.scroll_amount)
        self.zoom_var = tk.DoubleVar(value=self.zoom_sensitivity)
        self._slider(settings, 'Pinch sensitivity  (increase if missed)', self.sensitivity_var,
                     .30, .67, .01, self.on_tuning)
        self._slider(settings, 'Hand movement area  (lower = less travel)', self.reach_var,
                     60, 95, 1, self.on_tuning)
        self._slider(settings, 'Cursor responsiveness  (higher = quicker)', self.smoothing_var,
                     .7, 4.0, .1, self.on_tuning)
        self._slider(settings, 'Scroll speed', self.scroll_var, 1, 8, 1, self.on_tuning)
        self._slider(settings, 'Zoom distance per step (lower = faster)', self.zoom_var, .025, .12, .005, self.on_tuning)

        self.label(settings, '4  EXTRA POINTER FEATURES', 12, True, CYAN).pack(anchor='w', pady=(12, 7))
        self.precision_var = tk.BooleanVar(value=self.precision)
        self.freeze_var = tk.BooleanVar(value=self.freeze)
        self.auto_var = tk.BooleanVar(value=self.auto_click)
        self.horizontal_var = tk.BooleanVar(value=self.horizontal_scroll)
        self.two_scroll_var = tk.BooleanVar(value=self.two_finger_scroll)
        self._check(settings, 'Precision mode [P] — slower fine movement', self.precision_var,
                    self.on_options)
        self._check(settings, 'Freeze pointer [F]', self.freeze_var, self.on_options)
        self._check(settings, 'Dwell click after 1.3 sec (optional)', self.auto_var, self.on_options)
        self._check(settings, 'Thumb-scroll horizontally instead', self.horizontal_var,
                    self.on_options)
        self._check(settings, 'Two-finger scroll (raise index + middle, move up/down)',
                    self.two_scroll_var, self.on_options)
        self.button(settings, 'RESET CALIBRATION', self.reset_calibration).pack(fill='x', pady=(12, 0))
        self.button(settings, 'COMPETITION DEMO / GESTURE TEST', self.open_mouse_test).pack(fill='x', pady=(6, 0))

        footer = tk.Frame(self.root, bg=BG, padx=19, pady=9)
        footer.pack(fill='x')
        self.click_btn = self.button(footer, 'TEST CLICK  /  0', self.test_click)
        self.click_btn.pack(side='left', padx=(0, 9))
        self.button(footer, 'OPEN AIR DRAWING BOARD', self.open_board, True).pack(side='left', padx=(0, 9))
        self.button(footer, 'VIRTUAL KEYBOARD', self.open_keyboard).pack(side='left', padx=(0, 9))
        self.button(footer, 'CONTROL CENTER', self.open_control_center).pack(side='left', padx=(0,9))
        second_footer = tk.Frame(self.root, bg=BG, padx=19)
        second_footer.pack(fill='x')
        self.button(second_footer, 'ADVANCED SETTINGS', self.open_advanced_settings).pack(side='left', padx=(0,9))
        self.button(second_footer, 'TUTORIAL', self.open_tutorial).pack(side='left', padx=(0,9))
        self.voice_button = self.button(second_footer, 'VOICE: OFF', self.toggle_voice)
        self.voice_button.pack(side='left', padx=(0,9))
        self.button(second_footer, 'DEMO', self.open_mouse_test, True).pack(side='left', padx=(0,9))
        self.button(second_footer, 'HELP', self.show_help).pack(side='right')
        self.voice_status_label = self.label(self.root, 'Voice OFF - microphone not in use', 9, color=MUTED)
        self.voice_status_label.pack(anchor='w', padx=22, pady=(0, 2))
        self.label(self.root, 'Mouse: index click · middle right-click · ring double-click · 2 fingers scroll · 2 index fingers zoom  |  ESC stops',
                   10, color=MUTED).pack(anchor='w', padx=22, pady=(2, 11))

    def _slider(self, parent, title, var, low, high, step, command):
        self.label(parent, title, 9, color=TEXT).pack(anchor='w')
        tk.Scale(parent, from_=low, to=high, resolution=step, orient='horizontal',
                 variable=var, bg=PANEL, fg=MUTED, troughcolor=CARD,
                 highlightthickness=0, showvalue=True, length=315,
                 command=command).pack(fill='x')

    def _check(self, parent, text, var, command):
        tk.Checkbutton(parent, text=text, variable=var, command=command,
                       bg=PANEL, fg=TEXT, activebackground=PANEL, activeforeground=CYAN,
                       selectcolor=CARD, font=('Segoe UI', 9)).pack(anchor='w', pady=2)

    def _message(self, kind, payload):
        try:
            self.messages.put_nowait((kind, payload))
        except queue.Full:
            pass

    def _board_event(self, event):
        try:
            if self.board_feed.full():
                self.board_feed.get_nowait()
            self.board_feed.put_nowait(event)
        except queue.Empty:
            pass

    def get_settings(self):
        with self.lock:
            return {
                'sensitivity': self.sensitivity, 'reach': self.reach,
                'smoothing': self.smoothing, 'scroll_amount': self.scroll_amount,
                'zoom_sensitivity': self.zoom_sensitivity, 'two_finger_scroll': self.two_finger_scroll,
                'hand_choice': self.hand_choice, 'precision': self.precision,
                'freeze': self.freeze, 'auto_click': self.auto_click,
                'horizontal_scroll': self.horizontal_scroll,
                'gesture_shortcuts_enabled': self.gesture_shortcuts_enabled,
                'gesture_mappings': dict(self.gesture_mappings),
                'custom_gestures': dict(self.custom_gestures),
                'draw_lift_middle': self.draw_lift_middle,
                'voice_language': self.voice_language}

    def queue_save_settings(self):
        if self._save_after is not None:
            try:
                self.root.after_cancel(self._save_after)
            except tk.TclError:
                pass
        self._save_after = self.root.after(700, self.save_settings)

    def save_settings(self):
        self._save_after = None
        try:
            self.settings_store.set_current(self.get_settings())
        except (OSError, ValueError) as exc:
            self._message('feedback', 'Could not save settings: ' + str(exc))

    def apply_saved_settings(self, cfg):
        self.sensitivity_var.set(cfg['sensitivity'])
        self.reach_var.set(int(cfg['reach']*100))
        self.smoothing_var.set(cfg['smoothing'])
        self.scroll_var.set(cfg['scroll_amount'])
        self.zoom_var.set(cfg['zoom_sensitivity'])
        self.two_scroll_var.set(cfg['two_finger_scroll'])
        self.precision_var.set(cfg['precision'])
        self.freeze_var.set(cfg['freeze'])
        self.auto_var.set(cfg['auto_click'])
        self.horizontal_var.set(cfg['horizontal_scroll'])
        self.hand_var.set(cfg['hand_choice'])
        self.shortcuts_var.set(cfg['gesture_shortcuts_enabled'])
        self.draw_lift_var.set(cfg['draw_lift_middle'])
        self.voice_language_var.set(cfg['voice_language'])
        with self.lock:
            self.gesture_mappings = dict(cfg['gesture_mappings'])
            self.custom_gestures = dict(cfg['custom_gestures'])
        self.on_tuning()
        self.on_options()
        self.apply_advanced_settings()

    def on_tuning(self, *_):
        with self.lock:
            self.sensitivity = float(self.sensitivity_var.get())
            self.reach = float(self.reach_var.get()) / 100
            self.smoothing = float(self.smoothing_var.get())
            self.scroll_amount = int(self.scroll_var.get())
            self.zoom_sensitivity = float(self.zoom_var.get())
            self.reset_needed = True
        self.queue_save_settings()

    def on_options(self):
        with self.lock:
            self.precision = bool(self.precision_var.get())
            self.freeze = bool(self.freeze_var.get())
            self.auto_click = bool(self.auto_var.get())
            self.horizontal_scroll = bool(self.horizontal_var.get())
            self.two_finger_scroll = bool(self.two_scroll_var.get())
            self.reset_needed = True
        self.queue_save_settings()

    def toggle_freeze(self):
        self.freeze_var.set(not self.freeze_var.get())
        self.on_options()

    def toggle_precision(self):
        self.precision_var.set(not self.precision_var.get())
        self.on_options()

    def reset_calibration(self):
        self.sensitivity_var.set(.44)
        self.reach_var.set(78)
        self.smoothing_var.set(1.65)
        self.scroll_var.set(3)
        self.zoom_var.set(.055)
        self.on_tuning()
        self.feedback_label.config(text='Calibration reset to comfortable defaults')

    def set_mode(self, mode):
        with self.lock:
            self.mode = mode
            self.reset_needed = True
        mouse = mode == 'Mouse'
        self.mouse_button.config(bg=CYAN if mouse else CARD, fg=BG if mouse else TEXT)
        self.draw_button.config(bg=CARD if mouse else CYAN, fg=TEXT if mouse else BG)
        self.mode_hint.config(text=(
            'Index click/drag  |  Middle right-click  |  Ring double-click' if mouse else
            'Pinch ON → open fingers → draw freely → pinch OFF. Works in Air Drawing Board.'))
        if mode == 'Draw' and not self.board_visible:
            self.feedback_label.config(text='Open Air Drawing Board to see your ink')

    def set_enabled(self, active):
        with self.lock:
            self.enabled = bool(active) and self.camera_running
            self.reset_needed = True
            effective = self.enabled
        self.enable_button.config(text='PAUSE [ESC]' if effective else 'ENABLE',
                                  bg=GREEN if effective else CARD,
                                  fg=BG if effective else TEXT)
        self.feedback_label.config(text='Control active' if effective else 'Control paused')

    def toggle_enabled(self):
        with self.lock:
            new_value = not self.enabled
        self.set_enabled(new_value)

    def emergency_stop(self):
        self.set_enabled(False)
        if self.voice_enabled:
            self.toggle_voice()
        self._release_mouse()

    def toggle_camera(self):
        if self.camera_running:
            self.set_enabled(False)
            with self.lock:
                self.camera_running = False
                self.reset_needed = True
            self.camera_button.config(text='START CAMERA', bg=CYAN)
            return
        if self.worker and self.worker.is_alive():
            self.feedback_label.config(text='Previous camera session is stopping...')
            return
        with self.lock:
            self.camera_running = True
            self.reset_needed = True
        self.camera_button.config(text='STOP CAMERA', bg=RED)
        self.status_label.config(text='Opening webcam...', fg=CYAN)
        self.worker = threading.Thread(target=self.camera_loop, daemon=True)
        self.worker.start()

    def test_click(self):
        self.hit_count += 1
        self.click_btn.config(text=f'CLICK WORKS!  /  {self.hit_count}', bg=GREEN, fg=BG)
        self.feedback_label.config(text=f'Test click #{self.hit_count} succeeded')

    def open_board(self):
        if self.board is not None:
            try:
                if self.board.window.winfo_exists():
                    self.board.window.lift()
                    self.board.window.focus_force()
                    self.set_mode('Draw')
                    return
            except tk.TclError:
                pass
        self.board = DrawingBoard(self.root, on_close=self.board_closed)
        with self.lock:
            self.board_visible = True
        self.set_mode('Draw')

    def board_closed(self):
        with self.lock:
            self.board_visible = False
            self.reset_needed = True
        self.board = None
        self.set_mode('Mouse')

    def open_keyboard(self):
        if self.keyboard is not None:
            try:
                if self.keyboard.window.winfo_exists():
                    self.keyboard.window.lift()
                    return
            except tk.TclError:
                pass
        self.set_mode('Mouse')
        self.keyboard = VirtualKeyboard(self.root, self)

    def open_mouse_test(self):
        """Isolated targets for verifying genuine Windows click event sequences."""
        win = tk.Toplevel(self.root)
        win.title('Gesture App | Competition Demo')
        win.geometry('720x620')
        win.configure(bg=BG)
        win.transient(self.root)
        counters = {'left': 0, 'right': 0, 'double': 0}
        self.label(win, 'LIVE COMPETITION DEMO', 18, True, CYAN).pack(pady=(18, 8))
        self.label(win, 'Quick thumb+index = left   |   thumb+middle = right', 10).pack()
        self.label(win, 'Thumb+ring = double   |   or thumb+index twice quickly', 10).pack(pady=(0, 10))
        results = self.label(win, 'LEFT: 0     RIGHT: 0     DOUBLE: 0', 15, True, GREEN)
        results.pack(pady=10)
        target = tk.Label(win, text='CLICK / RIGHT-CLICK / DOUBLE-CLICK HERE',
                          font=('Segoe UI', 14, 'bold'), fg=TEXT, bg=CARD,
                          cursor='hand2', height=7, wraplength=540)
        target.pack(fill='both', padx=24, expand=True, pady=14)
        def register(kind):
            counters[kind] += 1
            results.config(text=(f"LEFT: {counters['left']}     RIGHT: {counters['right']}"
                                 f"     DOUBLE: {counters['double']}"))
            target.config(bg=GREEN if kind == 'double' else CYAN if kind == 'right' else '#334765',
                          fg=BG if kind != 'left' else TEXT)
        target.bind('<Button-1>', lambda _: register('left'))
        target.bind('<Button-3>', lambda _: register('right'))
        target.bind('<Double-Button-1>', lambda _: register('double'))
        test_state = {'zoom': 100, 'scroll': 0}
        info = self.label(win, 'ZOOM 100%   |   SCROLL 0', 12, True, CYAN)
        info.pack(pady=5)
        paper = tk.Canvas(win, bg=PANEL, height=145, highlightthickness=0)
        paper.pack(fill='x', padx=24, pady=5)
        def draw_test():
            paper.delete('all')
            z = test_state['zoom'] / 100
            offset = test_state['scroll']
            for i in range(20):
                y = 15 + i * 35 * z - offset
                paper.create_text(18, y, text=f'{i+1:02d}  •  Gesture App live gesture sample',
                                  anchor='w', fill=CYAN if i % 2 == 0 else TEXT,
                                  font=('Segoe UI', max(8, int(12*z)), 'bold'))
            info.config(text=f"ZOOM {test_state['zoom']}%   |   SCROLL {test_state['scroll']}")
        def scroll_test(event):
            test_state['scroll'] = int(clamp(test_state['scroll'] - event.delta/120*36, 0, 520))
            draw_test()
        def zoom_test(direction):
            test_state['zoom'] = int(clamp(test_state['zoom'] + direction*10, 50, 200))
            draw_test()
        paper.bind('<MouseWheel>', scroll_test)
        target.bind('<MouseWheel>', scroll_test)
        win.bind('<Control-equal>', lambda _: zoom_test(1))
        win.bind('<Control-plus>', lambda _: zoom_test(1))
        win.bind('<Control-minus>', lambda _: zoom_test(-1))
        draw_test()
        self.label(win, 'Scroll over sample: index + middle  |  Zoom: point both index fingers', 9, color=MUTED).pack()
        self.label(win, 'A double click may also increment LEFT once (the first press).',
                   9, color=MUTED).pack(pady=(0, 14))

    def show_help(self):
        messagebox.showinfo('GestureFlow Pro controls',
            'MOUSE MODE\n'
            'Move: index finger (hand visible)\n'
            'Left click: thumb + index, quick pinch then release\n'
            'Double click: thumb + ring pinch OR two quick thumb + index pinches\n'
            'Triple click: three quick thumb+index pinches\n'
            'Drag/drop: hold thumb+index ~0.5 sec, move, release\n'
            'Right click: thumb + middle finger pinch then release\n'
            'Scroll: raise index + middle, hold briefly and move your hand vertically\n'
            'Alternative scroll: close four fingers, thumb up/down\n'
            'Zoom: point index finger on BOTH hands, then spread/bring together\n'
            'If Zoom is too sensitive, INCREASE Zoom distance per step.\n\n'
            'AIR DRAW\n'
            'Click OPEN AIR DRAWING BOARD. First pinch switches pen ON;\n'
            'open fingers and write with your index finger.\n'
            'Raise the MIDDLE finger to lift the pen and reposition.\n'
            'Lower middle finger to continue. Next pinch switches pen OFF.\n'
            'Change pen size/color, erase, shapes, undo, redo, PNG/PDF.\n'
            'Save/open editable .gflow drawing projects.\n\n'
            'ESC stops tracking even if the app is not focused (Windows).\n'
            'Move physical mouse to TOP LEFT for PyAutoGUI fail-safe.')

    @staticmethod
    def _release_mouse():
        try:
            pyautogui.mouseUp(button='left', _pause=False)
        except Exception:
            # PyAutoGUI also applies its corner failsafe to mouseUp. Native
            # release avoids a stuck drag while keeping the failsafe enabled.
            try:
                import ctypes
                ctypes.windll.user32.mouse_event(0x0004, 0, 0, 0, 0)
            except (AttributeError, OSError):
                pass

    def _act(self, action):
        name, pos = action.kind, action.pos
        if name == 'click' and pos:
            pyautogui.click(int(pos[0]), int(pos[1]), _pause=False)
            self._message('feedback', 'LEFT CLICK')
        elif name == 'double_click' and pos:
            pyautogui.doubleClick(int(pos[0]), int(pos[1]), interval=.085, _pause=False)
            self._message('feedback', 'DOUBLE CLICK / RING PINCH')
        elif name in ('second_click', 'third_click') and pos:
            pyautogui.click(int(pos[0]), int(pos[1]), _pause=False)
            self._message('feedback', 'TRIPLE CLICK (3 taps)' if name == 'third_click' else 'DOUBLE CLICK (2 taps)')
        elif name == 'right_click' and pos:
            pyautogui.click(int(pos[0]), int(pos[1]), button='right', _pause=False)
            self._message('feedback', 'RIGHT CLICK')
        elif name == 'drag_start' and pos:
            pyautogui.moveTo(int(pos[0]), int(pos[1]), _pause=False)
            pyautogui.mouseDown(button='left', _pause=False)
            self._message('feedback', 'DRAG START — release pinch to drop')
        elif name == 'drag_end':
            self._release_mouse()
            self._message('feedback', 'DROP COMPLETE')

    def camera_loop(self):
        cam = None
        engine = MouseGestureEngine()
        airpen = AirPenGesture()
        zoom_engine = ZoomGestureEngine()
        finger_scroll = TwoFingerScrollEngine()
        thumb_scroll = ThumbScrollRepeater()
        sx, sy = OneEuro(), OneEuro()
        dx, dy = OneEuro(2.3, .021), OneEuro(2.3, .021)
        last_mouse = None
        last_raw = None
        last_visible = time.monotonic()
        lost_sent = False
        last_zoom = 0
        last_preview = 0
        prev_mode = None
        prev_enabled = False
        last_fps = time.monotonic()
        fps = 0.0
        dwell_origin = None
        dwell_started = None
        dwell_fired = False
        esc_previous = False
        frames_missed = 0
        candidate_gesture = None
        gesture_since = None
        last_gesture_at = 0.0
        needs_neutral = True
        try:
            cam = cv2.VideoCapture(self.camera_index, cv2.CAP_DSHOW)
            if not cam.isOpened():
                cam.release()
                cam = cv2.VideoCapture(self.camera_index)
            if not cam.isOpened():
                raise RuntimeError('Could not open camera. Check Windows camera permission and close other apps.')
            cv2.setUseOptimized(True)
            cam.set(cv2.CAP_PROP_FPS, 30)
            cam.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
            cam.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
            cam.set(cv2.CAP_PROP_BUFFERSIZE, 1)
            width, height = pyautogui.size()

            with mp_hands.Hands(static_image_mode=False, max_num_hands=2, model_complexity=0,
                                min_detection_confidence=.63, min_tracking_confidence=.65) as hands:
                while not self.stopping.is_set():
                    with self.lock:
                        if not self.camera_running:
                            break
                        enabled, mode = self.enabled, self.mode
                        sens, reach, smooth = self.sensitivity, self.reach, self.smoothing
                        precision, freeze = self.precision, self.freeze
                        auto, horizontal = self.auto_click, self.horizontal_scroll
                        scroll_size = self.scroll_amount
                        zoom_step_size = self.zoom_sensitivity
                        use_two_scroll = self.two_finger_scroll
                        board_visible = self.board_visible
                        hand_choice = self.hand_choice
                        draw_lift_middle = self.draw_lift_middle
                        shortcuts_enabled = self.gesture_shortcuts_enabled
                        mappings = dict(self.gesture_mappings)
                        custom = dict(self.custom_gestures)
                        calibration_phase = self.calibration_phase
                        reset = self.reset_needed
                        self.reset_needed = False

                    esc_down = global_escape_pressed()
                    if esc_down and not esc_previous and (enabled or self.voice_enabled):
                        with self.lock:
                            self.enabled = False
                            self.reset_needed = True
                        enabled = False
                        reset = True
                        self._message('emergency', 'ESC pressed: control paused')
                    esc_previous = esc_down

                    if reset or mode != prev_mode or enabled != prev_enabled:
                        for a in engine.stop():
                            self._act(a)
                        airpen.reset()
                        sx.reset(); sy.reset(); dx.reset(); dy.reset()
                        last_mouse = last_raw = None
                        dwell_origin = dwell_started = None
                        dwell_fired = False
                        thumb_scroll.reset()
                        finger_scroll.reset()
                        zoom_engine.reset()
                        candidate_gesture = None
                        gesture_since = None
                        needs_neutral = True
                        if mode == 'Draw':
                            self._board_event(('lost',))
                    prev_mode = mode
                    prev_enabled = enabled
                    engine.sensitivity = sens
                    airpen.detector.start = sens
                    sx.min_cutoff = sy.min_cutoff = smooth
                    zoom_engine.step = zoom_step_size

                    ok, frame = cam.read()
                    if not ok:
                        frames_missed += 1
                        if frames_missed > 25:
                            raise RuntimeError('Camera stopped returning frames. Close other camera apps.')
                        time.sleep(.015)
                        continue
                    frames_missed = 0
                    now = time.monotonic()
                    elapsed = max(now-last_fps, 1e-3)
                    fps = .15 / elapsed + .85 * fps if fps else 1.0 / elapsed
                    last_fps = now
                    frame = cv2.flip(frame, 1)
                    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                    rgb.flags.writeable = False
                    results = hands.process(rgb)
                    all_found = results.multi_hand_landmarks or []
                    all_labels = results.multi_handedness or []
                    hand_scores = []
                    found = []
                    for k, hand in enumerate(all_found):
                        if k < len(all_labels) and all_labels[k].classification:
                            classifier = all_labels[k].classification[0]
                            hand_label, hand_score = classifier.label, classifier.score
                        else:
                            hand_label, hand_score = 'Unknown', 0.0
                        found.append(hand)
                        hand_scores.append((hand_label, hand_score))
                    found, hand_scores = select_tracking_hands(
                        found, hand_scores, hand_choice, enabled and mode == 'Mouse')
                    with self.lock:
                        self.latest_pose = pose_vector(found[0].landmark) if len(found) == 1 else None
                    label = 'SHOW ONE HAND'
                    pose_readout = ''
                    ink = (110, 170, 200)
                    if found:
                        last_visible = now
                        lost_sent = False

                    if enabled and mode == 'Mouse' and len(found) >= 2:
                        # Zoom requires BOTH index fingers pointing; two random hands
                        # do not trigger a zoom. A brief hold + smoothing rejects jitter.
                        for a in engine.stop():
                            self._act(a)
                        airpen.reset()
                        finger_scroll.reset()
                        thumb_scroll.reset()
                        needs_neutral = True
                        sx.reset(); sy.reset()
                        z = zoom_engine.update(found[0].landmark, found[1].landmark, now)
                        if z:
                            pyautogui.hotkey('ctrl', '=' if z > 0 else '-', _pause=False)
                            self._message('feedback', 'ZOOM IN' if z > 0 else 'ZOOM OUT')
                        label = ('ZOOM ' + ('IN' if z > 0 else 'OUT' if z < 0 else 'READY')
                                 if zoom_engine.active else 'POINT BOTH INDEX FINGERS TO ZOOM')
                        ink = (50, 225, 190) if zoom_engine.active else (130, 170, 220)
                        last_mouse = last_raw = None
                    elif len(found) == 1:
                        zoom_engine.reset()
                        points = found[0].landmark
                        h_f, w_f = frame.shape[:2]
                        finger_pt = (int(points[8].x*w_f), int(points[8].y*h_f))
                        thumb_pt = (int(points[4].x*w_f), int(points[4].y*h_f))
                        cv2.circle(frame, finger_pt, 12, (255, 190, 35), 2)
                        cv2.line(frame, finger_pt, thumb_pt, (100, 210, 250), 2, cv2.LINE_AA)
                        left_ratio = pinch_ratio(points, 8)
                        right_ratio = pinch_ratio(points, 12)
                        double_ratio = pinch_ratio(points, 16)
                        known_pose = static_gesture_name(points)
                        custom_pose, custom_conf = match_custom_pose(points, custom)
                        if custom_pose:
                            pose_readout = f'  |  Custom pose: {custom_pose} ({custom_conf:.2f})'
                        elif known_pose:
                            pose_readout = f'  |  Gesture: {known_pose}'
                        if calibration_phase and len(found) == 1:
                            with self.lock:
                                if self.calibration_phase == calibration_phase:
                                    self.calibration_samples[calibration_phase].append(left_ratio)
                        tx, ty = cursor_from_hand(points, width, height, reach)
                        if mode == 'Mouse':
                            if enabled:
                                # Natural two-finger scrolling has priority over
                                # optional custom Peace-sign hotkeys.
                                two_active, two_ticks = (finger_scroll.update(points, now)
                                                          if use_two_scroll else (False, 0))
                                if not use_two_scroll:
                                    finger_scroll.reset()
                                raw_scroll = thumb_scroll_direction(points)
                                thumb_ticks = thumb_scroll.update(raw_scroll, now)
                                scrolling = (two_active or thumb_scroll.active) and not engine.busy
                                if scrolling:
                                    for a in engine.stop():
                                        self._act(a)
                                    ticks = two_ticks if two_active else thumb_ticks
                                    if ticks:
                                        (pyautogui.hscroll if horizontal else pyautogui.scroll)(
                                            scroll_size * ticks, _pause=False)
                                        self._message('feedback',
                                            ('HORIZONTAL ' if horizontal else '') +
                                            ('SCROLL UP' if ticks > 0 else 'SCROLL DOWN'))
                                    label = ('TWO-FINGER SCROLL' if two_active else 'THUMB SCROLL')
                                    ink = (50, 225, 180)
                                    candidate_gesture = gesture_since = None
                                    dwell_origin = dwell_started = None
                                    needs_neutral = True
                                    sx.reset(); sy.reset()
                                    last_mouse = last_raw = None
                                else:
                                    # Shortcuts must never fire during pinch or scroll.
                                    if shortcuts_enabled and not engine.busy and not two_active and not raw_scroll and left_ratio > sens + .18 and right_ratio > sens + .18:
                                        gesture_name = known_pose if known_pose is not None else custom_pose
                                        if gesture_name != candidate_gesture:
                                            candidate_gesture = gesture_name
                                            gesture_since = now if gesture_name else None
                                        elif (gesture_name and gesture_since is not None
                                              and now - gesture_since >= .85 and now - last_gesture_at >= 2.5):
                                            action = (mappings.get(gesture_name, 'None')
                                                      if gesture_name in mappings
                                                      else custom.get(gesture_name, {}).get('action','None'))
                                            if action != 'None' and action in ALLOWED_ACTIONS:
                                                self._message('action', action)
                                                last_gesture_at = now
                                            gesture_since = None
                                    else:
                                        candidate_gesture = gesture_since = None
                                    px = sx.update(tx, now)
                                    py = sy.update(ty, now)
                                    if precision:
                                        if last_mouse is None:
                                            last_mouse = tuple(pyautogui.position())
                                        if last_raw is not None:
                                            mx = last_mouse[0] + (tx-last_raw[0])*.28
                                            my = last_mouse[1] + (ty-last_raw[1])*.28
                                            last_mouse = (clamp(mx, 8, width-9), clamp(my, 8, height-9))
                                        px, py = last_mouse
                                        last_raw = (tx, ty)
                                    else:
                                        last_mouse = (px, py)
                                    anchor_pos = pyautogui.position() if freeze else last_mouse
                                    if needs_neutral and min(left_ratio, right_ratio, double_ratio) > sens + .19:
                                        needs_neutral = False
                                    actions = ([] if needs_neutral else
                                               engine.update(left_ratio, right_ratio, now, anchor_pos, double_ratio))
                                    if not freeze and any(a.kind == 'drag_end' for a in actions):
                                        pyautogui.moveTo(int(px), int(py), _pause=False)
                                    for action in actions:
                                        self._act(action)
                                    # No cursor jump on the same frame as a short click.
                                    is_click_frame = any(a.kind in (
                                        'click', 'second_click', 'third_click', 'right_click', 'double_click') for a in actions)
                                    if not freeze and not is_click_frame and (not engine.busy or engine.dragging):
                                        pyautogui.moveTo(int(px), int(py), _pause=False)
                                    label = ('OPEN HAND TO ARM' if needs_neutral else 'DRAGGING' if engine.dragging else
                                             'PINCH' if engine.busy else 'MOUSE ACTIVE')
                                    ink = (60, 220, 160) if engine.dragging else (80, 220, 255)
                                    # Dwell click is off by default. Pinches always cancel the dwell.
                                    if auto and not needs_neutral and not engine.busy and not freeze:
                                        pos = (float(px), float(py))
                                        if dwell_origin is None or math.dist(pos, dwell_origin) > 20:
                                            dwell_origin, dwell_started, dwell_fired = pos, now, False
                                        elif not dwell_fired and dwell_started and now-dwell_started > 1.3:
                                            pyautogui.click(int(px), int(py), _pause=False)
                                            self._message('feedback', 'AUTO / DWELL CLICK')
                                            dwell_fired = True
                                    else:
                                        dwell_origin = dwell_started = None
                            else:
                                label = 'PREVIEW / PAUSED'
                        else:  # DRAW MODE — never moves or presses the Windows mouse.
                            for a in engine.stop():
                                self._act(a)
                            if enabled and board_visible:
                                switched, drawing = airpen.update(left_ratio)
                                if switched:
                                    self._message('feedback', 'AIR PEN ON' if airpen.pen_on else 'AIR PEN OFF')
                                    dx.reset(); dy.reset()
                                margin = (1.0-reach)/2
                                nx = clamp((points[8].x-margin)/reach, 0, 1)
                                ny = clamp((points[8].y-margin)/reach, 0, 1)
                                # Raise the middle finger to LIFT pen between letters/words,
                                # without having to pinch OFF and ON again.
                                pen_lift = (draw_lift_middle and
                                            points[12].y < points[10].y - .035)
                                drawing = drawing and not pen_lift
                                # Pen OFF still feeds tracking to show a visible hover cursor.
                                self._board_event(('point', nx, ny, drawing, airpen.pen_on, now))
                                label = ('PEN LIFT / REPOSITION' if pen_lift and airpen.pen_on else
                                         'DRAWING' if drawing else
                                         'PEN ON / OPEN FINGERS' if airpen.pen_on else 'PEN OFF / PINCH')
                                ink = (40, 220, 155) if drawing else (60, 210, 255)
                            else:
                                label = 'OPEN BOARD + ENABLE'
                    else:
                        if mode == 'Draw' and not lost_sent:
                            self._board_event(('lost',))
                        if now-last_visible > .27 and not lost_sent:
                            with self.lock:
                                self.latest_pose = None
                            candidate_gesture = gesture_since = None
                            for a in engine.stop():
                                self._act(a)
                            airpen.lost()
                            sx.reset(); sy.reset(); dx.reset(); dy.reset()
                            last_mouse = last_raw = None
                            dwell_origin = dwell_started = None
                            zoom_engine.reset()
                            finger_scroll.reset()
                            thumb_scroll.reset()
                            needs_neutral = True
                            self._board_event(('lost',))
                            lost_sent = True
                        label = 'HAND NOT FOUND'
                    cv2.rectangle(frame, (0,0), (frame.shape[1], 55), (10, 16, 34), -1)
                    cv2.putText(frame, f'{mode.upper()} | {label}', (13, 36),
                                cv2.FONT_HERSHEY_SIMPLEX, .69, ink, 2, cv2.LINE_AA)
                    cv2.putText(frame, f'FPS {fps:.0f}   ESC = PAUSE', (12, frame.shape[0]-14),
                                cv2.FONT_HERSHEY_SIMPLEX, .55, (245,245,245), 2, cv2.LINE_AA)
                    if now-last_preview > (.085 if fps < 22 else .065):
                        score = (f'  |  Hand: {hand_scores[0][0]} ({hand_scores[0][1]:.2f})'
                                 if hand_scores else '')
                        pinch_info = f'  |  Pinch ratio: {left_ratio:.2f}' if len(found) == 1 else ''
                        self._message('stats', f'FPS: {fps:.0f}  |  Hands: {len(found)}  |  Mode: {mode}' + score + pinch_info + pose_readout)
                        # Landmarks only on preview frames => less CPU and smoother tracking.
                        for hand in found:
                            mp_draw.draw_landmarks(frame, hand, mp_hands.HAND_CONNECTIONS)
                        ok, jpg = cv2.imencode('.jpg', frame, [int(cv2.IMWRITE_JPEG_QUALITY), 76])
                        if ok:
                            try:
                                if self.feed.full():
                                    self.feed.get_nowait()
                                self.feed.put_nowait(jpg.tobytes())
                            except queue.Empty:
                                pass
                        last_preview = now
        except pyautogui.FailSafeException:
            self._message('error', 'Safety stop: mouse reached top-left corner. Control stopped.')
        except Exception as exc:
            self._message('error', f'{type(exc).__name__}: {exc}')
        finally:
            for a in engine.stop():
                try: self._act(a)
                except Exception: pass
            self._release_mouse()
            if cam is not None:
                cam.release()
            with self.lock:
                self.enabled = False
                self.camera_running = False
            self._board_event(('lost',))
            self._message('stopped', None)

    def update_ui(self):
        if self.stopping.is_set():
            return
        esc = global_escape_pressed()
        if esc and not self._ui_escape_previous and (self.enabled or self.voice_enabled):
            self.emergency_stop()
        self._ui_escape_previous = esc
        try:
            for _ in range(60):
                kind, payload = self.messages.get_nowait()
                if kind == 'feedback':
                    self.feedback_label.config(text=payload)
                elif kind == 'stats':
                    self.stats_label.config(text=payload)
                    self.status_label.config(text='Camera connected', fg=GREEN)
                elif kind == 'action':
                    if self.enabled:
                        self.perform_safe_action(payload)
                elif kind == 'voice':
                    session, action, report = payload
                    # Never execute an already-queued command after OFF or a restart.
                    if self.voice_enabled and session == self._voice_session:
                        self.feedback_label.config(text=report)
                        if action:
                            self.perform_safe_action(action)
                elif kind == 'voice_state':
                    session, state, report = payload
                    if self.voice_enabled and session == self._voice_session:
                        if state == 'error':
                            self.voice_enabled = False
                            self._voice_session += 1
                            self.voice_listener.stop()
                            self._show_voice_state(report, False)
                            self.voice_status_label.config(fg=RED)
                        elif state == 'listening':
                            self._show_voice_state(report, True)
                        elif state in ('warning', 'ignored'):
                            self.voice_status_label.config(text=report, fg=MUTED)
                elif kind == 'emergency':
                    self.emergency_stop()
                    self.feedback_label.config(text=payload)
                elif kind == 'error':
                    self.feedback_label.config(text=payload)
                    self.status_label.config(text='Controller stopped (error)', fg=RED)
                    messagebox.showerror('GestureFlow error', payload)
                elif kind == 'stopped':
                    self.camera_button.config(text='START CAMERA', bg=CYAN)
                    self.enable_button.config(text='ENABLE', bg=CARD, fg=TEXT)
                    self.preview.config(image=self.brand_icon, text='Camera stopped — Start camera', compound='center')
                    self.status_label.config(text='Camera is off', fg=MUTED)
        except queue.Empty:
            pass
        try:
            while True:
                jpg = self.feed.get_nowait()
                im = Image.open(io.BytesIO(jpg)).convert('RGB')
                max_w = max(400, self.preview.winfo_width()-12)
                max_h = max(300, self.preview.winfo_height()-12)
                im.thumbnail((max_w, max_h))
                self.photo = ImageTk.PhotoImage(im)
                self.preview.config(image=self.photo, text='', compound='none')
        except queue.Empty:
            pass
        try:
            for _ in range(20):
                evt = self.board_feed.get_nowait()
                if not self.board_visible or self.board is None:
                    continue
                if evt[0] == 'point':
                    self.board.apply_hand(*evt[1:])
                elif evt[0] == 'lost':
                    self.board.hand_lost()
        except queue.Empty:
            pass
        self.root.after(35, self.update_ui)

    def close(self):
        if self._save_after is not None:
            try: self.root.after_cancel(self._save_after)
            except tk.TclError: pass
        self.save_settings()
        self.stopping.set()
        self.voice_enabled = False
        self._voice_session += 1
        self.voice_listener.stop()
        with self.lock:
            self.enabled = False
            self.camera_running = False
        self._release_mouse()
        self.root.destroy()

    def run(self):
        self.root.mainloop()


class VirtualKeyboard:
    """Keep the previous local keyboard from the supplied GestureFlow Easy project."""
    def __init__(self, parent, app):
        self.app = app
        self.window = tk.Toplevel(parent)
        self.window.title('GestureFlow | Virtual Keyboard')
        self.window.geometry('820x455')
        self.window.configure(bg=BG)
        self.window.protocol('WM_DELETE_WINDOW', self.close)
        self.shift = False
        tk.Label(self.window, text='VIRTUAL KEYBOARD — pinch to select a key',
                 font=('Segoe UI', 15, 'bold'), bg=BG, fg=CYAN).pack(pady=10)
        self.text = tk.Text(self.window, height=4, bg='#050915', fg=TEXT,
                            insertbackground=CYAN, font=('Consolas', 14), wrap='word')
        self.text.pack(fill='x', padx=15, pady=5)
        rows = ['1234567890', 'QWERTYUIOP', 'ASDFGHJKL', 'ZXCVBNM']
        for letters in rows:
            bar = tk.Frame(self.window, bg=BG)
            bar.pack(fill='x', padx=14, pady=4)
            for c in letters:
                self._key(bar, c).pack(side='left', expand=True, fill='x', padx=2)
        bar = tk.Frame(self.window, bg=BG)
        bar.pack(fill='x', padx=14, pady=5)
        for c in ('SHIFT', 'SPACE', 'BACKSPACE', 'ENTER', 'CLEAR', 'COPY'):
            self._key(bar, c).pack(side='left', expand=True, fill='x', padx=3)
        self.text.focus_set()

    def _key(self, parent, name):
        return tk.Button(parent, text=name, command=lambda: self.press(name),
                         bg=CARD, fg=TEXT, relief='flat', pady=8, padx=4)

    def press(self, name):
        if name == 'SHIFT':
            self.shift = not self.shift
        elif name == 'SPACE':
            self.text.insert('end-1c', ' ')
        elif name == 'ENTER':
            self.text.insert('end-1c', '\n')
        elif name == 'BACKSPACE':
            if self.text.compare('end-1c', '>', '1.0'):
                self.text.delete('end-2c', 'end-1c')
        elif name == 'CLEAR':
            self.text.delete('1.0', 'end')
        elif name == 'COPY':
            data = self.text.get('1.0', 'end-1c')
            self.window.clipboard_clear()
            self.window.clipboard_append(data)
            self.app.feedback_label.config(text='Keyboard text copied')
        else:
            self.text.insert('end-1c', name if self.shift else name.lower())

    def close(self):
        self.window.destroy()
        self.app.keyboard = None


if __name__ == '__main__':
    GestureFlowApp().run()

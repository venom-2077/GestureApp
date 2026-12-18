"""Extra Windows/Tk controls, profiles, calibration and optional static pose training."""
import math
import time
import tkinter as tk
from tkinter import messagebox, simpledialog, ttk
from feature_modules import (ALLOWED_ACTIONS, STATIC_GESTURES,
                             calibrated_pinch_threshold, pose_vector)
from system_actions import perform_action

BG='#0b1020'
PANEL='#141c31'
TEXT='#f5f7ff'
CYAN='#50dbff'


class ExtraUI:
    def open_control_center(self):
        w=tk.Toplevel(self.root)
        w.title('GestureFlow Pro | Windows, Presentation & Media')
        w.geometry('800x570')
        w.configure(bg=BG)
        tk.Label(w, text='COMPUTER CONTROL CENTER', bg=BG, fg=CYAN,
                 font=('Segoe UI',18,'bold')).pack(pady=15)
        sections = {
            'Windows & Productivity': ('Screenshot','Copy','Paste','Select All','Undo','Redo',
                                       'Switch Window','Show Desktop','File Explorer',
                                       'Windows Keyboard','Minimize Window','Maximize Window'),
            'PowerPoint / Presentations': ('Previous Slide','Next Slide','Start Slideshow','Exit Slideshow','Zoom In','Zoom Out'),
            'Media': ('Volume Up','Volume Down','Mute','Media Play/Pause','Previous Track','Next Track',
                      'Brightness Up','Brightness Down')
        }
        for heading, names in sections.items():
            group=tk.LabelFrame(w, text=heading, bg=PANEL, fg=CYAN, padx=8, pady=9,
                                font=('Segoe UI',11,'bold'))
            group.pack(fill='x', padx=16, pady=6)
            for i,name in enumerate(names):
                tk.Button(group, text=name, command=lambda n=name:self.perform_safe_action(n),
                          bg='#1d2940', fg=TEXT, relief='flat', padx=7, pady=8, width=17,
                          font=('Segoe UI',9)).grid(row=i//4,column=i%4, sticky='ew', padx=3,pady=3)
        tk.Button(w,text='LOCK WINDOWS (ASKS BEFORE LOCKING)',
                  command=self.confirm_lock, bg='#352433', fg=TEXT).pack(pady=10)
        tk.Label(w,text='Gestures and these buttons control Windows; web demo is limited to its own page.',
                 bg=BG, fg='#a7b8d2').pack()

    def confirm_lock(self):
        if messagebox.askyesno('Lock Windows','Lock this Windows session now?',parent=self.root):
            self.perform_safe_action('Lock Screen')

    def perform_safe_action(self, name):
        try:
            result=perform_action(name)
            self.feedback_label.config(text=result)
        except Exception as exc:
            self.feedback_label.config(text='Action failed: '+str(exc))
            messagebox.showwarning('Action unavailable',str(exc),parent=self.root)

    def open_advanced_settings(self):
        w=tk.Toplevel(self.root)
        w.title('GestureFlow Pro | Advanced Settings & Profiles')
        w.geometry('590x620')
        w.configure(bg=BG)
        tk.Label(w,text='ADVANCED SETTINGS',bg=BG,fg=CYAN,
                 font=('Segoe UI',17,'bold')).pack(pady=14)
        options=tk.Frame(w,bg=PANEL,padx=15,pady=12)
        options.pack(fill='x',padx=15)
        tk.Label(options,text='Tracked hand (MediaPipe mirrored camera):',bg=PANEL,fg=TEXT).pack(anchor='w')
        ttk.Combobox(options,textvariable=self.hand_var,values=['Any','Left','Right'],
                     state='readonly').pack(fill='x',pady=5)
        tk.Checkbutton(options,text='ENABLE custom / static gesture shortcuts',
                       variable=self.shortcuts_var,bg=PANEL,fg=TEXT,selectcolor=BG,
                       activebackground=PANEL).pack(anchor='w',pady=6)
        tk.Checkbutton(options,text='Lift drawing pen by raising middle finger',
                       variable=self.draw_lift_var,bg=PANEL,fg=TEXT,selectcolor=BG,
                       activebackground=PANEL).pack(anchor='w',pady=6)
        tk.Label(options,text='Voice recognition language:',bg=PANEL,fg=TEXT).pack(anchor='w',pady=(8,0))
        ttk.Combobox(options,textvariable=self.voice_language_var,
                     values=['en-US','ar-EG','offline-en'],state='readonly').pack(fill='x',pady=5)
        tk.Button(options,text='APPLY & SAVE SETTINGS', command=self.apply_advanced_settings,
                  bg=CYAN,fg=BG,relief='flat',pady=8).pack(fill='x',pady=8)
        group=tk.LabelFrame(w,text='Named user profiles',bg=PANEL,fg=CYAN,padx=10,pady=10)
        group.pack(fill='x',padx=15,pady=12)
        ttk.Combobox(group,textvariable=self.profile_var,
                     values=list(self.settings_store.profiles),state='readonly').pack(fill='x')
        row=tk.Frame(group,bg=PANEL); row.pack(fill='x',pady=7)
        tk.Button(row,text='LOAD PROFILE',command=self.load_profile).pack(side='left',expand=True,fill='x',padx=3)
        tk.Button(row,text='SAVE AS NEW PROFILE',command=self.new_profile).pack(side='left',expand=True,fill='x',padx=3)
        tk.Label(w,text='Settings are automatically saved under your Windows AppData folder.',
                 bg=BG,fg='#b6c3d5',wraplength=500).pack(pady=7)
        for label,fn in [('CALIBRATE PINCH USING YOUR HAND',self.start_calibration),
                         ('CONFIGURE GESTURE SHORTCUTS',self.open_gesture_mappings),
                         ('TRAIN A CUSTOM STATIC GESTURE',self.open_train_pose)]:
            tk.Button(w,text=label,command=fn,bg='#1d2940',fg=TEXT,pady=10,
                      relief='flat').pack(fill='x',padx=15,pady=4)
        self.profile_window=w

    def apply_advanced_settings(self):
        with self.lock:
            self.hand_choice=self.hand_var.get()
            self.gesture_shortcuts_enabled=self.shortcuts_var.get()
            self.draw_lift_middle=self.draw_lift_var.get()
            self.voice_language=self.voice_language_var.get()
            self.reset_needed=True
        self.queue_save_settings()
        self.feedback_label.config(text='Advanced settings saved')

    def load_profile(self):
        name=self.profile_var.get()
        if name not in self.settings_store.profiles: return
        self.settings_store.select(name)
        self.apply_saved_settings(self.settings_store.current())
        self.feedback_label.config(text='Loaded profile: '+name)

    def new_profile(self):
        name=simpledialog.askstring('New profile','Profile name:',parent=self.root)
        if name is None: return
        try:
            self.apply_advanced_settings()
            self.settings_store.create_profile(name,self.get_settings())
            self.profile_var.set(name)
            self.feedback_label.config(text='Saved new profile: '+name)
        except ValueError as exc:
            messagebox.showwarning('Profile',str(exc),parent=self.root)

    def open_gesture_mappings(self):
        w=tk.Toplevel(self.root);w.title('Built-in Gesture Mapping');w.geometry('630x350')
        w.configure(bg=BG)
        tk.Label(w,text='STATIC GESTURE SHORTCUTS',bg=BG,fg=CYAN,
                 font=('Segoe UI',16,'bold')).pack(pady=13)
        vals={}
        for name in STATIC_GESTURES:
            line=tk.Frame(w,bg=PANEL,pady=7,padx=9);line.pack(fill='x',padx=18,pady=5)
            tk.Label(line,text=name,bg=PANEL,fg=TEXT,width=18,anchor='w').pack(side='left')
            var=tk.StringVar(value=self.gesture_mappings.get(name,'None'))
            ttk.Combobox(line,textvariable=var,values=ALLOWED_ACTIONS,state='readonly',width=29).pack(side='right')
            vals[name]=var
        tk.Label(w,text='Hold one selected pose ~0.85 seconds. Shortcut mode starts OFF for safety.\n'
                        'Gesture shortcuts run only in Mouse mode when not clicking/dragging.',
                 bg=BG,fg='#abc3d8').pack(pady=10)
        def save():
            with self.lock:
                self.gesture_mappings={k:v.get() for k,v in vals.items()}
            self.queue_save_settings()
            w.destroy()
        tk.Button(w,text='SAVE MAPPINGS',command=save,bg=CYAN,fg=BG,pady=10).pack(fill='x',padx=18)

    def open_train_pose(self):
        w=tk.Toplevel(self.root)
        w.title('Train One Static Hand Pose')
        w.geometry('610x380');w.configure(bg=BG)
        tk.Label(w,text='CUSTOM STATIC GESTURE TRAINING',bg=BG,fg=CYAN,
                 font=('Segoe UI',15,'bold')).pack(pady=13)
        tk.Label(w,text='Camera must be ON. Hold the same DISTINCT static pose. Capture 3 samples.',
                 bg=BG,fg=TEXT,wraplength=550).pack(pady=8)
        name=tk.StringVar(value='My gesture')
        action=tk.StringVar(value='Screenshot')
        tk.Entry(w,textvariable=name,font=('Segoe UI',12)).pack(fill='x',padx=25,pady=6)
        ttk.Combobox(w,textvariable=action,values=ALLOWED_ACTIONS,
                     state='readonly').pack(fill='x',padx=25,pady=7)
        samples=[]
        status=tk.Label(w,text='Samples captured: 0 / 3',bg=BG,fg=CYAN)
        status.pack(pady=10)
        def capture():
            with self.lock:
                sample=list(self.latest_pose) if self.latest_pose else None
            if sample is None:
                status.config(text='No hand visible. Turn on camera and show one hand.',fg='#ffb87d')
                return
            samples.append(sample)
            status.config(text=f'Samples captured: {len(samples)} / 3',fg=CYAN)
        def save():
            label=name.get().strip()
            if not label or len(label)>30:
                messagebox.showwarning('Training','Name must be 1 to 30 characters',parent=w);return
            if len(samples)<3:
                messagebox.showwarning('Training','Capture at least 3 samples',parent=w);return
            with self.lock:
                self.custom_gestures[label]={'samples':samples[:10],'action':action.get()}
            self.queue_save_settings()
            w.destroy()
            self.feedback_label.config(text='Trained custom pose: '+label)
        tk.Button(w,text='CAPTURE CURRENT HAND POSE',command=capture,bg='#1d2940',
                  fg=TEXT,pady=10).pack(fill='x',padx=25,pady=6)
        tk.Button(w,text='SAVE TRAINED POSE',command=save,bg=CYAN,
                  fg=BG,pady=10).pack(fill='x',padx=25,pady=6)
        tk.Label(w,text='This uses example matching, not a deep-learning motion model.\n'
                        'Enable shortcuts in Advanced Settings after training.',
                 bg=BG,fg='#b8c2da').pack(pady=9)

    def start_calibration(self):
        with self.lock:
            if not self.camera_running:
                messagebox.showwarning('Calibration','Start the camera first.',parent=self.root)
                return
        self.set_enabled(False)
        w=tk.Toplevel(self.root);w.title('Automatic Pinch Calibration')
        w.geometry('560x280');w.configure(bg=BG)
        instruction=tk.Label(w,text='Get ready. OPEN your thumb and index finger.',
                             font=('Segoe UI',15,'bold'),bg=BG,fg=CYAN,wraplength=480)
        instruction.pack(expand=True,padx=20,pady=20)
        tk.Label(w,text='Two 3-second samples: open hand, then pinched fingertips.',
                 bg=BG,fg=TEXT).pack(pady=6)
        def start_phase(phase):
            with self.lock:
                self.calibration_phase=phase
                self.calibration_samples[phase]=[]
        def next_phase():
            with self.lock: self.calibration_phase=None
            instruction.config(text='Now PINCH thumb + index together; hold steady.',fg='#57e5a3')
            w.after(1500,lambda:(start_phase('closed'),w.after(3000,finish)))
        def finish():
            with self.lock:
                self.calibration_phase=None
                samples={k:list(v) for k,v in self.calibration_samples.items()}
            try:
                value=calibrated_pinch_threshold(samples['open'],samples['closed'])
                self.sensitivity_var.set(value)
                self.on_tuning()
                instruction.config(text=f'Calibration complete! Pinch threshold = {value:.2f}.\n'
                                         'You can now close this window.',fg='#57e5a3')
                self.feedback_label.config(text=f'Calibrated sensitivity = {value:.2f}')
            except ValueError as e:
                instruction.config(text='Calibration failed: '+str(e)+'\nTry again with better lighting.',fg='#ffb87d')
        def onclose():
            with self.lock: self.calibration_phase=None
            w.destroy()
        w.protocol('WM_DELETE_WINDOW',onclose)
        w.after(1300,lambda:(start_phase('open'),w.after(3000,next_phase)))

    def open_tutorial(self):
        w=tk.Toplevel(self.root);w.title('GestureFlow | Live Gesture Tutorial')
        w.geometry('740x520');w.configure(bg=BG)
        tk.Label(w,text='LIVE INTERACTIVE TUTORIAL',bg=BG,fg=CYAN,
                 font=('Segoe UI',18,'bold')).pack(pady=12)
        instructions=(
            '1) START CAMERA then ENABLE. Hold ONE hand in view.\n\n'
            '2) MOUSE: move index finger to move cursor.\n'
            '   Thumb + index quick pinch/release = LEFT CLICK.\n'
            '   Two quick pinches = DOUBLE CLICK. Hold ~0.5s = DRAG.\n'
            '   Thumb + middle pinch/release = RIGHT CLICK.\n'
            '   Fold fingers and point thumb up/down = SCROLL.\n\n'
            '3) DRAW: OPEN AIR DRAWING BOARD. Pinch once to set PEN ON.\n'
            '   Open fingers and move your index finger to draw.\n'
            '   Pinch again to set PEN OFF.\n'
            '   Middle-finger pen lift is optional in Advanced Settings.\n\n'
            '4) EMERGENCY: press ESC at any time; mouse corner fail-safe remains on.\n\n'
            '5) If gestures are missed: use CALIBRATE in Advanced Settings.\n'
            '   Inspect FPS and pinch ratio under the camera.\n'
        )
        text=tk.Text(w,wrap='word',font=('Segoe UI',12),bg=PANEL,fg=TEXT,relief='flat',padx=20,pady=15)
        text.pack(fill='both',expand=True,padx=15,pady=7)
        text.insert('1.0',instructions)
        text.config(state='disabled')
        tk.Button(w,text='OPEN TEST CLICK / RETURN TO MAIN WINDOW',
                  command=lambda:(w.destroy(),self.root.lift()),bg=CYAN,fg=BG,pady=8).pack(pady=10)

    def toggle_voice(self):
        """ON continuously listens; OFF drops callbacks and releases mic."""
        if self.voice_enabled:
            self.voice_enabled = False
            self._voice_session += 1  # Invalidate late worker results immediately.
            self.voice_listener.stop()
            self._show_voice_state('Voice OFF - microphone shutting down', False)
            self._confirm_voice_off(self._voice_session)
        else:
            self.voice_enabled = True
            self._voice_session += 1
            self._show_voice_state('Voice ON - starting microphone...', True)
            self._start_voice_when_ready(self._voice_session)

    def _show_voice_state(self, message, enabled):
        self.voice_button.config(
            text='VOICE: ON' if enabled else 'VOICE: OFF',
            bg='#57e5a3' if enabled else '#1d2940',
            fg='#0b1020' if enabled else '#f5f7ff',
        )
        self.voice_status_label.config(text=message, fg='#57e5a3' if enabled else '#afbed5')

    def _start_voice_when_ready(self, session):
        # On a rapid OFF -> ON, wait for the previous worker to close its mic;
        # never allow two microphone readers at the same time.
        if self.stopping.is_set() or not self.voice_enabled or session != self._voice_session:
            return
        language = self.voice_language_var.get()
        started = self.voice_listener.start(
            lambda action, report: self._message('voice', (session, action, report)),
            language,
            lambda state, report: self._message('voice_state', (session, state, report)),
        )
        if not started:
            self.voice_status_label.config(text='Voice ON - waiting for microphone to be released...')
            self.root.after(150, lambda: self._start_voice_when_ready(session))


    def _confirm_voice_off(self, session):
        """Show OFF as soon as the old listener has released the microphone."""
        if self.stopping.is_set() or self.voice_enabled or session != self._voice_session:
            return
        if self.voice_listener.is_running():
            self.root.after(150, lambda: self._confirm_voice_off(session))
        else:
            self._show_voice_state('Voice OFF - microphone not in use', False)

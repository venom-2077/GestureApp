"""In-app Air Pen board. All Tkinter calls are performed on the Tk main thread.

The worker sends normalized coordinates instead of simulating mouseDown/mouseUp.
This is what makes continuous handwriting independent of Windows drag events.
"""
from __future__ import annotations
import math
import copy
import json
from datetime import datetime
import tkinter as tk
from tkinter import colorchooser, filedialog, messagebox, ttk
from PIL import Image, ImageDraw
from gesture_logic import OneEuro, clamp
from feature_modules import classify_stroke, distance_point_segment, app_data_path

DARK = '#0b1020'
PANEL = '#151e32'
CYAN = '#50dbff'
WHITE = '#ffffff'
COLORS = ['#141b2b', '#ee385c', '#2386ff', '#10a67c', '#f39c2f', '#934ef5']
TOOLS = ('Pen', 'Eraser', 'Line', 'Rectangle', 'Ellipse', 'Arrow')


class DrawingBoard:
    def __init__(self, parent, on_close=None):
        self.window = tk.Toplevel(parent)
        self.window.title('GestureFlow Pro | Air Pen Studio')
        self.window.geometry('1120x760')
        self.window.minsize(680, 510)
        self.window.configure(bg=DARK)
        self.window.protocol('WM_DELETE_WINDOW', self.close)
        self.on_close = on_close

        self.tool_var = tk.StringVar(value='Pen')
        self.width_var = tk.IntVar(value=5)
        self.color = COLORS[0]
        self.strokes = []
        self.undo_stack = []
        self.redo_stack = []
        self.current = None
        self.current_item = None
        self.pointer_item = None
        self.filter_x = OneEuro(2.0, .017)
        self.filter_y = OneEuro(2.0, .017)
        self.last_sample = None
        self.pen_status = 'OFF'
        self.smart_shape_var = tk.BooleanVar(value=False)
        self._eraser_undo_created = False
        self.erasing = False
        self.output_x = 0
        self.output_y = 0

        bar = tk.Frame(self.window, bg=PANEL, padx=14, pady=10)
        bar.pack(fill='x')
        tk.Label(bar, text='AIR PEN STUDIO', bg=PANEL, fg=CYAN,
                 font=('Segoe UI', 17, 'bold')).pack(side='left', padx=(0, 18))
        self.status = tk.Label(bar, text='PEN OFF · pinch to switch ON',
                               bg=PANEL, fg=WHITE, font=('Segoe UI', 10, 'bold'))
        self.status.pack(side='left')

        tools = tk.Frame(self.window, bg=DARK, padx=12, pady=9)
        tools.pack(fill='x')
        tk.Label(tools, text='Tool', bg=DARK, fg=WHITE).pack(side='left', padx=5)
        selector = ttk.Combobox(tools, textvariable=self.tool_var, values=TOOLS,
                                width=12, state='readonly')
        selector.pack(side='left', padx=(0, 10))
        selector.bind('<<ComboboxSelected>>', lambda _: self.break_stroke())
        tk.Label(tools, text='Size', bg=DARK, fg=WHITE).pack(side='left')
        tk.Scale(tools, from_=2, to=28, orient='horizontal', bg=DARK, fg=WHITE,
                 highlightthickness=0, troughcolor=PANEL, variable=self.width_var,
                 length=125).pack(side='left')

        for color in COLORS:
            tk.Button(tools, width=2, height=1, bg=color, relief='flat',
                      command=lambda c=color: self.choose_color(c)).pack(side='left', padx=2)
        tk.Button(tools, text='MORE', command=self.pick_color, bg=PANEL,
                  fg=WHITE).pack(side='left', padx=(6, 10))

        commands = tk.Frame(self.window, bg=DARK, padx=12)
        commands.pack(fill='x', pady=(0, 9))
        for title, command in [('UNDO', self.undo), ('REDO', self.redo),
                               ('CLEAR', self.clear), ('SAVE PNG', lambda: self.save('png')),
                               ('SAVE PDF', lambda: self.save('pdf')),
                               ('SAVE PROJECT', self.save_project),
                               ('OPEN PROJECT', self.load_project)]:
            tk.Button(commands, text=title, command=command, bg=PANEL, fg=WHITE,
                      relief='flat', padx=12, pady=8).pack(side='left', padx=3)
        tk.Checkbutton(commands, text='SMART SHAPES', variable=self.smart_shape_var,
                       bg=DARK, fg=CYAN, selectcolor=PANEL, activebackground=DARK,
                       activeforeground=WHITE).pack(side='left', padx=8)
        tk.Label(commands, text='Pinch: ON/OFF  |  Middle finger UP: pen lift / move',
                 bg=DARK, fg='#abc3d8', font=('Segoe UI', 9)).pack(side='right', padx=6)

        extras = tk.Frame(self.window, bg=DARK, padx=12)
        extras.pack(fill='x', pady=(0, 8))
        for title, command in [('SAVE TO GALLERY', self.save_gallery),
                               ('OPEN GALLERY', self.open_gallery),
                               ('HANDWRITING OCR (OPTIONAL)', self.ocr_text)]:
            tk.Button(extras, text=title, command=command, bg=PANEL, fg=WHITE,
                      relief='flat', padx=11, pady=7).pack(side='left', padx=3)
        tk.Label(extras, text='Eraser removes whole touched strokes', bg=DARK,
                 fg='#abc3d8', font=('Segoe UI', 9)).pack(side='right')

        self.canvas = tk.Canvas(self.window, bg=WHITE, highlightthickness=0,
                                cursor='crosshair')
        self.canvas.pack(fill='both', expand=True, padx=14, pady=(0, 14))
        self.canvas.bind('<ButtonPress-1>', self.manual_start)
        self.canvas.bind('<B1-Motion>', self.manual_move)
        self.canvas.bind('<ButtonRelease-1>', lambda _: self.break_stroke())
        self.window.bind('<Control-z>', lambda _: self.undo())
        self.window.bind('<Control-y>', lambda _: self.redo())
        self.window.bind('<Escape>', lambda _: self.break_stroke())

    def choose_color(self, color):
        self.break_stroke()
        self.color = color

    def pick_color(self):
        picked = colorchooser.askcolor(color=self.color, parent=self.window)[1]
        if picked:
            self.choose_color(picked)

    def _new_stroke(self, x, y):
        tool = self.tool_var.get()
        if tool == 'Eraser':
            self.erasing = True
            self._eraser_undo_created = False
            self.current = {'tool': 'Eraser'}
            self._erase_at(x, y)
            return
        self.undo_stack.append(copy.deepcopy(self.strokes))
        self.redo_stack.clear()
        stroke = {'tool': tool, 'color': WHITE if tool == 'Eraser' else self.color,
                  'width': int(self.width_var.get()), 'points': [(x, y)]}
        self.strokes.append(stroke)
        self.current = stroke
        self.current_item = self._create_item(stroke)

    def _create_item(self, stroke):
        pts = stroke['points']
        tool, color, width = stroke['tool'], stroke['color'], stroke['width']
        a, b = pts[0], pts[-1]
        if tool in ('Pen', 'Eraser'):
            coords = [v for p in pts for v in p]
            if len(coords) == 2:
                coords += coords
            return self.canvas.create_line(*coords, fill=color, width=width,
                                           smooth=True, splinesteps=18,
                                           capstyle='round', joinstyle='round',
                                           tags='ink')
        if tool == 'Rectangle':
            return self.canvas.create_rectangle(*a, *b, outline=color, width=width, tags='ink')
        if tool == 'Ellipse':
            return self.canvas.create_oval(*a, *b, outline=color, width=width, tags='ink')
        return self.canvas.create_line(*a, *b, fill=color, width=width,
                                       capstyle='round', tags='ink',
                                       arrow='last' if tool == 'Arrow' else 'none')

    def _redraw(self):
        self.canvas.delete('ink')
        for stroke in self.strokes:
            self._create_item(stroke)
        self.current_item = None
        self.current = None
        if self.pointer_item is not None:
            self.canvas.tag_raise(self.pointer_item)

    def _erase_at(self, x, y):
        """A genuine vector eraser, removing touched strokes from the data model.

        A single undo restores the entire erasing movement.
        """
        radius = max(8, int(self.width_var.get()) * 1.5)
        kept = []
        deleted = False
        for stroke in self.strokes:
            pts = stroke['points']
            hit = any(math.dist((x,y), pt) < radius + stroke['width']/2 for pt in pts[::max(1,len(pts)//150)])
            if not hit and len(pts) > 1:
                hit = any(distance_point_segment(x, y, *a, *b) <= radius + stroke['width']/2
                          for a,b in zip(pts,pts[1:]))
            if hit:
                deleted = True
            else:
                kept.append(stroke)
        if deleted:
            if not self._eraser_undo_created:
                self.undo_stack.append(copy.deepcopy(self.strokes))
                self.redo_stack.clear()
                self._eraser_undo_created = True
            self.strokes = kept
            self._redraw()
            # _redraw clears the current state; keep eraser active.
            self.current = {'tool':'Eraser'}

    def _append(self, x, y):
        if self.erasing and self.current is not None:
            self._erase_at(x, y)
            return
        if self.current is None:
            self._new_stroke(x, y)
            return
        stroke = self.current
        points = stroke['points']
        if stroke['tool'] in ('Pen', 'Eraser'):
            if math.dist((x, y), points[-1]) < 1.3:
                return
            points.append((x, y))
            coords = [value for point in points for value in point]
            self.canvas.coords(self.current_item, *coords)
        else:
            if len(points) == 1:
                points.append((x, y))
            else:
                points[-1] = (x, y)
            self.canvas.coords(self.current_item, *points[0], *points[-1])

    def break_stroke(self):
        if (self.current is not None and self.current.get('tool') == 'Pen'
                and self.smart_shape_var.get()):
            detected = classify_stroke(self.current['points'])
            if detected:
                self.current['tool'] = detected
                self._redraw()
                self.status.config(text='SMART SHAPE: ' + detected, fg=CYAN)
        self.current = None
        self.current_item = None
        self.last_sample = None
        self.erasing = False
        self._eraser_undo_created = False
        self.filter_x.reset()
        self.filter_y.reset()

    def apply_hand(self, nx, ny, draw_active, pen_on, now):
        """Called from the UI thread, coordinates are normalized [0,1]."""
        if not self.window.winfo_exists():
            return
        w, h = self.canvas.winfo_width(), self.canvas.winfo_height()
        if w < 10 or h < 10:
            return
        target_x, target_y = clamp(nx, 0, 1) * (w - 1), clamp(ny, 0, 1) * (h - 1)
        # A tracking discontinuity must never draw a long diagonal connector.
        if self.last_sample is not None:
            oldx, oldy, oldt = self.last_sample
            if (now - oldt > .22 or
                math.dist((target_x,target_y), (oldx,oldy)) > max(95, math.hypot(w,h)*.16)):
                self.break_stroke()
        self.last_sample = (target_x, target_y, now)
        x = self.filter_x.update(target_x, now)
        y = self.filter_y.update(target_y, now)
        self.output_x, self.output_y = x, y

        status = 'DRAWING' if draw_active else ('READY' if pen_on else 'OFF')
        if self.pen_status != status:
            self.status.config(text=f'PEN {status}  ·  pinch to toggle',
                               fg='#57e5a3' if pen_on else WHITE)
            self.pen_status = status
        if self.pointer_item is None:
            self.pointer_item = self.canvas.create_oval(x-7, y-7, x+7, y+7,
                                                        outline='#ee385c', width=2, tags='pointer')
        else:
            self.canvas.coords(self.pointer_item, x-7, y-7, x+7, y+7)
            self.canvas.tag_raise(self.pointer_item)
        if draw_active:
            self._append(x, y)
        else:
            # End the stroke only once while retaining a smooth hover cursor.
            if self.current is not None:
                self.break_stroke()

    def hand_lost(self):
        self.break_stroke()
        self.status.configure(text='HAND LOST · reposition your hand', fg='#ffb87d')

    def manual_start(self, event):
        self.break_stroke()
        self._new_stroke(event.x, event.y)

    def manual_move(self, event):
        self._append(event.x, event.y)

    def undo(self):
        self.break_stroke()
        if self.undo_stack:
            self.redo_stack.append(copy.deepcopy(self.strokes))
            self.strokes = self.undo_stack.pop()
            self._redraw()

    def redo(self):
        self.break_stroke()
        if self.redo_stack:
            self.undo_stack.append(copy.deepcopy(self.strokes))
            self.strokes = self.redo_stack.pop()
            self._redraw()

    def clear(self):
        self.break_stroke()
        if self.strokes:
            self.undo_stack.append(copy.deepcopy(self.strokes))
            self.strokes = []
            self.redo_stack.clear()
            self._redraw()

    def _render_export(self):
        scale = 2
        w = max(1, self.canvas.winfo_width())
        h = max(1, self.canvas.winfo_height())
        image = Image.new('RGB', (w * scale, h * scale), 'white')
        draw = ImageDraw.Draw(image)
        for stroke in self.strokes:
            pts = [(round(x*scale), round(y*scale)) for x, y in stroke['points']]
            t, color = stroke['tool'], stroke['color']
            width = max(2, stroke['width'] * scale)
            if t in ('Pen', 'Eraser', 'Line', 'Arrow'):
                if len(pts) == 1:
                    x, y = pts[0]
                    r = width // 2
                    draw.ellipse((x-r, y-r, x+r, y+r), fill=color)
                else:
                    draw.line(pts if t in ('Pen', 'Eraser') else [pts[0], pts[-1]],
                              fill=color, width=width, joint='curve')
                    if t in ('Pen', 'Eraser'):
                        r = width // 2
                        for x, y in (pts[0], pts[-1]):
                            draw.ellipse((x-r,y-r,x+r,y+r), fill=color)
                    if t == 'Arrow':
                        (ax, ay), (bx, by) = pts[0], pts[-1]
                        angle = math.atan2(by-ay, bx-ax)
                        wing = 18*scale
                        for sign in (-1, 1):
                            px = bx-wing*math.cos(angle+sign*.48)
                            py = by-wing*math.sin(angle+sign*.48)
                            draw.line([(bx, by), (px, py)], fill=color, width=width)
            elif t in ('Rectangle', 'Ellipse') and len(pts) >= 2:
                a, b = pts[0], pts[-1]
                bbox = [min(a[0],b[0]), min(a[1],b[1]), max(a[0],b[0]), max(a[1],b[1])]
                if t == 'Rectangle':
                    draw.rectangle(bbox, outline=color, width=width)
                else:
                    draw.ellipse(bbox, outline=color, width=width)
        return image.resize((w,h), Image.Resampling.LANCZOS)

    def save_project(self):
        """Portable editable project containing colors, widths and shape points."""
        path = filedialog.asksaveasfilename(parent=self.window,
                    defaultextension='.gflow', filetypes=[('GestureFlow project', '*.gflow')])
        if not path:
            return
        try:
            with open(path, 'w', encoding='utf-8') as output:
                json.dump({'format': 'GestureFlow-AirPen-1', 'strokes': self.strokes},
                          output, ensure_ascii=False)
            self.status.config(text='PROJECT SAVED', fg='#57e5a3')
        except (OSError, ValueError) as exc:
            messagebox.showerror('Could not save project', str(exc), parent=self.window)

    def load_project(self, path=None):
        if path is None:
            path = filedialog.askopenfilename(parent=self.window,
                                             filetypes=[('GestureFlow project', '*.gflow')])
        if not path:
            return
        try:
            import os
            if os.path.getsize(path) > 15_000_000:
                raise ValueError('File is larger than the 15 MB project limit')
            with open(path, 'r', encoding='utf-8') as src:
                project = json.load(src)
            if project.get('format') != 'GestureFlow-AirPen-1':
                raise ValueError('Unrecognized GestureFlow project format')
            strokes = project.get('strokes')
            if not isinstance(strokes, list) or len(strokes) > 50_000:
                raise ValueError('Invalid project strokes')
            checked = []
            for item in strokes:
                if not isinstance(item, dict):
                    raise ValueError('Invalid stroke object')
                tool, color, width, pts = (item.get('tool'), item.get('color'),
                                           item.get('width'), item.get('points'))
                if tool not in TOOLS or not isinstance(color, str) or len(color) != 7 or not color.startswith('#'):
                    raise ValueError('Invalid tool or color')
                if not isinstance(width, int) or not (1 <= width <= 100):
                    raise ValueError('Invalid stroke width')
                if not isinstance(pts, list) or not (1 <= len(pts) <= 50_000):
                    raise ValueError('Invalid stroke points')
                for pt in pts:
                    if (not isinstance(pt, (list, tuple)) or len(pt) != 2 or
                        not all(isinstance(v, (int, float)) and math.isfinite(v) and -10000 < v < 10000 for v in pt)):
                        raise ValueError('Invalid coordinate')
                checked.append({'tool':tool, 'color':color, 'width':width,
                                'points':[tuple(p) for p in pts]})
            self.break_stroke()
            self.undo_stack.append(copy.deepcopy(self.strokes))
            self.strokes = checked
            self.redo_stack.clear()
            self._redraw()
            self.status.config(text='PROJECT OPENED', fg='#57e5a3')
        except (OSError, ValueError, TypeError, KeyError, json.JSONDecodeError) as exc:
            messagebox.showerror('Could not open project', str(exc), parent=self.window)

    def save(self, extension):
        path = filedialog.asksaveasfilename(parent=self.window,
                defaultextension='.'+extension,
                filetypes=[(extension.upper()+' file', '*.'+extension)])
        if not path:
            return
        try:
            image = self._render_export()
            image.save(path, 'PDF' if extension == 'pdf' else 'PNG')
            self.status.configure(text=f'SAVED: {path}', fg='#57e5a3')
        except Exception as exc:
            messagebox.showerror('Export error', str(exc), parent=self.window)


    def save_gallery(self):
        try:
            gallery = app_data_path() / 'Gallery'
            gallery.mkdir(parents=True, exist_ok=True)
            stamp = datetime.now().strftime('%Y%m%d_%H%M%S_%f')
            base = gallery / ('Drawing_' + stamp)
            with (base.with_suffix('.gflow')).open('w', encoding='utf-8') as output:
                json.dump({'format': 'GestureFlow-AirPen-1', 'strokes': self.strokes}, output)
            self._render_export().save(base.with_suffix('.png'))
            self.status.config(text='Saved to gallery: ' + stamp, fg='#57e5a3')
        except (OSError, ValueError) as exc:
            messagebox.showerror('Gallery', str(exc), parent=self.window)

    def open_gallery(self):
        gallery = app_data_path() / 'Gallery'
        projects = sorted(gallery.glob('*.gflow'), reverse=True) if gallery.exists() else []
        if not projects:
            messagebox.showinfo('Gallery', 'No drawings yet. Click SAVE TO GALLERY.', parent=self.window)
            return
        window = tk.Toplevel(self.window)
        window.title('GestureFlow Drawing Gallery')
        window.geometry('540x370')
        lst = tk.Listbox(window, font=('Segoe UI', 11))
        lst.pack(fill='both', expand=True, padx=12, pady=12)
        for project in projects:
            lst.insert('end', project.stem)
        def open_selected():
            idx = lst.curselection()
            if idx:
                self.load_project(str(projects[idx[0]]))
                window.destroy()
        tk.Button(window, text='OPEN SELECTED PROJECT', command=open_selected).pack(pady=10)
        lst.bind('<Double-Button-1>', lambda _: open_selected())

    def ocr_text(self):
        """Optional on-device OCR using Tesseract; needs an installed OCR engine.
        Accuracy on cursive air-writing is experimental, not guaranteed.
        """
        try:
            import pytesseract
            text = pytesseract.image_to_string(self._render_export(), config='--psm 6', lang='eng')
            if not text.strip():
                text = '(No legible text detected. Try larger block letters.)'
            popup = tk.Toplevel(self.window)
            popup.title('Experimental handwriting OCR')
            popup.geometry('650x400')
            tk.Label(popup, text='OCR output (edit or copy):').pack(anchor='w', padx=12, pady=8)
            field = tk.Text(popup, wrap='word', font=('Consolas', 12))
            field.pack(fill='both', expand=True, padx=12, pady=8)
            field.insert('1.0', text)
            def copy_text():
                popup.clipboard_clear()
                popup.clipboard_append(field.get('1.0','end-1c'))
            tk.Button(popup, text='COPY TEXT', command=copy_text).pack(pady=8)
        except (ImportError, Exception) as exc:
            messagebox.showinfo('Optional OCR setup',
                'OCR is optional. Install Tesseract OCR for Windows and add its folder to PATH, '
                'then run: .venv\\Scripts\\python.exe -m pip install pytesseract\n\n'
                'Air handwriting recognition is experimental.\n\nDetails: ' + str(exc),
                parent=self.window)

    def close(self):
        self.break_stroke()
        if self.on_close:
            self.on_close()
        self.window.destroy()

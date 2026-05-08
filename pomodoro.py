"""Pomodoro Timer - Native Desktop App (Python + tkinter)"""

import tkinter as tk
import math
import time
import threading
import platform
import os
import sys

IS_WIN = platform.system() == 'Windows'

# ── Constants ─────────────────────────────────────────────────────
MODES = {
    'work':  {'label': '专注', 'minutes': 25, 'color': '#e94560', 'icon': '🍅'},
    'short': {'label': '短休', 'minutes': 5,  'color': '#4ecdc4', 'icon': '☕'},
    'long':  {'label': '长休', 'minutes': 15, 'color': '#45b7d1', 'icon': '🌿'},
}

WINDOW_W = 380
WINDOW_H = 520
RING_R = 130
RING_W = 10
CENTER = (WINDOW_W // 2, 178)
FONT_TIMER = ('Segoe UI', 62, 'bold')
FONT_LABEL = ('Microsoft YaHei UI', 11)
FONT_BTN   = ('Segoe UI', 28)
FONT_MODE  = ('Microsoft YaHei UI', 11, 'bold')
FONT_INFO  = ('Microsoft YaHei UI', 10)
FONT_HINT  = ('Microsoft YaHei UI', 9)

# ── Sound ──────────────────────────────────────────────────────────
if IS_WIN:
    import winsound
    def beep(freq, ms):
        winsound.Beep(freq, ms)
    def play_alarm():
        beep(660, 150)
        time.sleep(0.18)
        beep(880, 150)
        time.sleep(0.18)
        beep(1100, 280)
else:
    def play_alarm():
        try:
            print('\a')  # terminal bell fallback
        except:
            pass


# ── App Class ──────────────────────────────────────────────────────
class PomodoroApp:
    def __init__(self):
        self.mode = 'work'
        self.seconds_left = MODES['work']['minutes'] * 60
        self.total_secs = self.seconds_left
        self.running = False
        self.session_count = 0
        self.after_id = None

        # Root window (must be first before any tk.Vars)
        self.root = tk.Tk()
        self.always_on_top = tk.BooleanVar(value=True)
        self.root.title('番茄钟')
        self.root.geometry(f'{WINDOW_W}x{WINDOW_H}')
        self.root.resizable(False, False)
        self.root.configure(bg='#1a1a2e')
        self.root.attributes('-topmost', True)

        # Center window
        self.root.update_idletasks()
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        x = (sw - WINDOW_W) // 2
        y = (sh - WINDOW_H) // 2
        self.root.geometry(f'+{x}+{y}')

        # Try to set icon
        try:
            self.root.iconbitmap(default='')
        except:
            pass

        self._build_ui()
        self._update_ring()
        self._update_time_display()
        self._bind_keys()

        # Handle window close
        self.root.protocol('WM_DELETE_WINDOW', self._on_close)

    # ── UI Construction ──────────────────────────────────────────
    def _build_ui(self):
        bg   = '#1a1a2e'
        surf = '#16213e'
        fg   = '#eeeeee'
        dim  = '#999999'

        # Mode switch frame
        mode_frame = tk.Frame(self.root, bg=bg)
        mode_frame.place(relx=0.5, y=18, anchor='n')

        self.mode_btns = {}
        for key in ('work', 'short', 'long'):
            btn = tk.Button(
                mode_frame, text=f'{MODES[key]["icon"]} {MODES[key]["label"]}',
                font=FONT_MODE, bg=bg, fg=dim, bd=0,
                activebackground=surf, activeforeground=fg,
                cursor='hand2',
                command=lambda k=key: self._switch_mode(k),
            )
            btn.pack(side='left', padx=3, ipadx=12, ipady=7)
            self.mode_btns[key] = btn

        self._style_mode_btn('work', MODES['work']['color'], active=True)

        # Canvas for ring
        self.canvas = tk.Canvas(
            self.root, width=WINDOW_W, height=260, bg=bg,
            highlightthickness=0, bd=0,
        )
        self.canvas.place(x=0, y=58)

        # Draw background ring
        self.canvas.create_oval(
            CENTER[0] - RING_R, CENTER[1] - RING_R,
            CENTER[0] + RING_R, CENTER[1] + RING_R,
            outline='#252545', width=RING_W, fill='',
        )
        # Progress arc (drawn on update)
        self.ring_arc = None

        # Time display (label over canvas)
        self.time_var = tk.StringVar(value='25:00')
        self.time_label = tk.Label(
            self.root, textvariable=self.time_var,
            font=FONT_TIMER, bg=bg, fg=fg,
        )
        self.time_label.place(relx=0.5, y=CENTER[1] - 8, anchor='center')

        # Status label
        self.status_var = tk.StringVar(value='准备开始')
        self.status_label = tk.Label(
            self.root, textvariable=self.status_var,
            font=FONT_LABEL, bg=bg, fg=dim,
        )
        self.status_label.place(relx=0.5, y=CENTER[1] + 36, anchor='center')

        # Control buttons frame
        ctrl_frame = tk.Frame(self.root, bg=bg)
        ctrl_frame.place(relx=0.5, y=340, anchor='n')

        self.btn_start = tk.Button(
            ctrl_frame, text='▶', font=FONT_BTN,
            bg=MODES['work']['color'], fg='white', bd=0,
            activebackground='#ff6b81', activeforeground='white',
            width=2, height=1, cursor='hand2',
            command=self._toggle_timer,
        )
        self.btn_start.pack(side='left', padx=8)

        self.btn_reset = tk.Button(
            ctrl_frame, text='↻', font=('Segoe UI', 20),
            bg=bg, fg=dim, bd=2,
            activebackground=surf, activeforeground=fg,
            width=2, height=1, cursor='hand2',
            command=self._reset,
        )
        self.btn_reset.pack(side='left', padx=8)

        # Session info
        self.session_var = tk.StringVar(value='已完成 0 个番茄')
        tk.Label(
            self.root, textvariable=self.session_var,
            font=FONT_INFO, bg=bg, fg=dim,
        ).place(relx=0.5, y=400, anchor='n')

        # Dot indicators (4 dots)
        dot_frame = tk.Frame(self.root, bg=bg)
        dot_frame.place(relx=0.5, y=424, anchor='n')

        self.dots = []
        for i in range(4):
            dot = tk.Canvas(
                dot_frame, width=12, height=12, bg=bg,
                highlightthickness=0,
            )
            dot.create_oval(2, 2, 10, 10, fill='#252545', outline='')
            dot.pack(side='left', padx=5)
            self.dots.append(dot)

        tk.Label(
            self.root, text='每 4 个番茄后长休',
            font=('Microsoft YaHei UI', 8), bg=bg, fg='#555555',
        ).place(relx=0.5, y=446, anchor='n')

        # Bottom bar: always-on-top toggle + quit
        bar_frame = tk.Frame(self.root, bg=bg)
        bar_frame.place(relx=0.5, y=476, anchor='n')

        self.top_cb = tk.Checkbutton(
            bar_frame, text='置顶', variable=self.always_on_top,
            font=('Microsoft YaHei UI', 8), bg=bg, fg='#555',
            selectcolor=bg, activebackground=bg,
            activeforeground='#555', cursor='hand2',
            command=self._toggle_always_on_top,
        )
        self.top_cb.pack(side='left', padx=8)

        tk.Label(bar_frame, text='·', font=('Segoe UI', 8), bg=bg, fg='#444').pack(side='left')

        tk.Button(
            bar_frame, text='退出', font=('Microsoft YaHei UI', 8),
            bg=bg, fg='#555', bd=0, cursor='hand2',
            activebackground=bg, activeforeground=fg,
            command=self._on_close,
        ).pack(side='left', padx=8)

        # Keyboard hint
        tk.Label(
            self.root, text='Space 开始/暂停  ·  R 重置  ·  1/2/3 切换模式',
            font=FONT_HINT, bg=bg, fg='#444444',
        ).place(relx=0.5, y=500, anchor='s')

    # ── Mode styling ─────────────────────────────────────────────
    def _style_mode_btn(self, key, color, active=False):
        btn = self.mode_btns[key]
        if active:
            btn.configure(bg=color, fg='white', activebackground=color)
        else:
            btn.configure(bg='#1a1a2e', fg='#999999', activebackground='#16213e')

    # ── Ring drawing ─────────────────────────────────────────────
    def _update_ring(self):
        frac = self.seconds_left / self.total_secs
        angle = frac * 360  # remaining degrees
        color = MODES[self.mode]['color']

        # Delete old arc
        if self.ring_arc is not None:
            self.canvas.delete(self.ring_arc)

        if frac > 0:
            # Draw arc from top (90°) clockwise showing remaining time
            start = 90
            extent = angle
            bbox = (
                CENTER[0] - RING_R, CENTER[1] - RING_R,
                CENTER[0] + RING_R, CENTER[1] + RING_R,
            )
            self.ring_arc = self.canvas.create_arc(
                bbox, start=start, extent=extent,
                outline=color, width=RING_W, style='arc',
            )
        else:
            self.ring_arc = None

    # ── Time display ─────────────────────────────────────────────
    def _update_time_display(self):
        m = self.seconds_left // 60
        s = self.seconds_left % 60
        self.time_var.set(f'{m:02d}:{s:02d}')
        # Also set window title
        self.root.title(f'{m:02d}:{s:02d} · {MODES[self.mode]["label"]} · 番茄钟')

    # ── Dot indicators ───────────────────────────────────────────
    def _update_dots(self):
        filled = self.session_count % 4
        fill_color = MODES['work']['color']
        for i, dot in enumerate(self.dots):
            color = fill_color if i < filled else '#252545'
            dot.delete('all')
            dot.create_oval(2, 2, 10, 10, fill=color, outline='')

    # ── Timer logic ──────────────────────────────────────────────
    def _toggle_timer(self):
        if self.running:
            self._pause()
        else:
            self._start()

    def _start(self):
        self.running = True
        self.btn_start.configure(text='⏸')
        self.status_var.set('进行中')
        self._tick()

    def _pause(self):
        self.running = False
        if self.after_id:
            self.root.after_cancel(self.after_id)
            self.after_id = None
        self.btn_start.configure(text='▶')
        self.status_var.set('暂停中')

    def _reset(self):
        self._pause()
        self.seconds_left = MODES[self.mode]['minutes'] * 60
        self.total_secs = self.seconds_left
        self.status_var.set('准备开始')
        self._update_time_display()
        self._update_ring()

    def _tick(self):
        if not self.running:
            return

        if self.seconds_left > 0:
            self.seconds_left -= 1
            self._update_time_display()
            self._update_ring()
            self.after_id = self.root.after(1000, self._tick)
        else:
            # Timer done
            self.running = False
            self.btn_start.configure(text='▶')
            self.status_var.set('完成！')
            self._update_time_display()
            self._update_ring()

            if self.mode == 'work':
                self.session_count += 1
                self.session_var.set(f'已完成 {self.session_count} 个番茄')
                self._update_dots()

                next_mode = 'long' if self.session_count % 4 == 0 else 'short'
                self._flash_notification(f'番茄完成！共 {self.session_count} 个，休息一下～')
                threading.Thread(target=play_alarm, daemon=True).start()
                self.root.after(800, lambda: self._switch_mode(next_mode, auto_start=True))

            else:
                self._flash_notification('休息结束，开始新的番茄吧！')
                threading.Thread(target=play_alarm, daemon=True).start()
                self.root.after(800, lambda: self._switch_mode('work', auto_start=True))

    def _switch_mode(self, new_mode, auto_start=False):
        self._pause()
        self.mode = new_mode
        cfg = MODES[new_mode]
        self.seconds_left = cfg['minutes'] * 60
        self.total_secs = self.seconds_left
        self.status_var.set('准备开始')

        # Update mode buttons
        for key in MODES:
            self._style_mode_btn(key, MODES[key]['color'], active=(key == new_mode))

        # Update start button color
        self.btn_start.configure(
            bg=cfg['color'],
            activebackground=cfg['color'].replace('e9', 'ff').replace('45', '6b'),
        )

        self._update_time_display()
        self._update_ring()

        if auto_start:
            self._start()

    # ── Notification (title flash) ───────────────────────────────
    def _flash_notification(self, msg):
        # Briefly flash the window title bar on Windows
        old_title = self.root.title()
        self.root.title(msg)
        self.root.bell()
        self.root.after(2000, lambda: self.root.title(old_title))

    # ── Always on top toggle ─────────────────────────────────────
    def _toggle_always_on_top(self):
        self.root.attributes('-topmost', self.always_on_top.get())

    # ── Keyboard bindings ────────────────────────────────────────
    def _bind_keys(self):
        self.root.bind('<space>', lambda e: self._toggle_timer())
        self.root.bind('<KeyPress-r>', lambda e: self._reset())
        self.root.bind('<KeyPress-R>', lambda e: self._reset())
        self.root.bind('<KeyPress-1>', lambda e: self._switch_mode('work'))
        self.root.bind('<KeyPress-2>', lambda e: self._switch_mode('short'))
        self.root.bind('<KeyPress-3>', lambda e: self._switch_mode('long'))
        self.root.bind('<Escape>', lambda e: self.root.iconify())

    def _on_close(self):
        self._pause()
        self.root.destroy()

    def run(self):
        self.root.mainloop()


# ── Entry point ─────────────────────────────────────────────────────
if __name__ == '__main__':
    app = PomodoroApp()
    app.run()

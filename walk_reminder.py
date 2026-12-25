"""起来走走 — 一个轻巧的 Windows 久坐提醒。

只使用 Python 标准库。默认每 45 分钟提醒一次；关闭主窗口会退出程序，
最小化主窗口则显示桌面倒计时条。可用 --minutes N 和 --test 启动。
"""

from __future__ import annotations

import argparse
import ctypes
import math
import os
import sys
import time
import tkinter as tk
from tkinter import messagebox
from dataclasses import dataclass
from typing import Callable

try:
    import winsound
except ImportError:  # 便于在非 Windows 系统阅读、检查代码
    winsound = None

try:
    import winreg
except ImportError:
    winreg = None


RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
STARTUP_VALUE_NAME = "WalkReminder"


def startup_command() -> str:
    """当前程序在 Windows 登录时应运行的命令。"""
    if getattr(sys, "frozen", False):
        return f'"{os.path.realpath(sys.executable)}"'
    # 与 launch.vbs 一致，优先使用不显示控制台窗口的 Python 启动器。
    executable = os.path.realpath(sys.executable)
    if os.path.basename(executable).lower() == "python.exe":
        pythonw = os.path.join(os.path.dirname(executable), "pythonw.exe")
        if os.path.isfile(pythonw):
            executable = pythonw
    return f'"{executable}" "{os.path.realpath(os.path.abspath(__file__))}"'


def read_startup_command() -> str | None:
    """读取本程序在当前用户下的启动命令，未设置时返回 None。"""
    if winreg is None:
        return None
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            value, _ = winreg.QueryValueEx(key, STARTUP_VALUE_NAME)
            return str(value)
    except FileNotFoundError:
        return None


def set_auto_start(enabled: bool) -> None:
    """只修改当前用户的启动项；调用方负责向用户显示系统错误。"""
    if winreg is None:
        raise OSError("开机自动运行仅支持 Windows")
    if enabled:
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            winreg.SetValueEx(key, STARTUP_VALUE_NAME, 0, winreg.REG_SZ,
                              startup_command())
    else:
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0,
                                winreg.KEY_SET_VALUE) as key:
                winreg.DeleteValue(key, STARTUP_VALUE_NAME)
        except FileNotFoundError:
            pass


def auto_start_enabled() -> bool:
    """读取选项状态；程序移动位置后，尽量更新启动命令。"""
    if winreg is None:
        return False
    try:
        saved_command = read_startup_command()
        if saved_command is not None and saved_command != startup_command():
            set_auto_start(True)
        return saved_command is not None
    except OSError:
        return False


# 温暖、安静的配色，避免健康提醒本身成为视觉负担。
CREAM = "#F7F6F1"
WHITE = "#FFFFFF"
INK = "#27352F"
MUTED = "#7B837C"
GREEN = "#326454"
PALE_GREEN = "#E6EFE6"
CORAL = "#E98568"
PALE_CORAL = "#F9E9DE"
LINE = "#E8E9E2"
YELLOW = "#F3C96B"
DEFAULT_MINUTES = 45


def font(size: int, weight: str = "normal") -> tuple[str, int, str]:
    return ("Microsoft YaHei UI", size, weight)


@dataclass
class ReminderClock:
    """独立的计时逻辑；暂停时保留剩余的整秒。"""

    interval_seconds: int = DEFAULT_MINUTES * 60
    remaining_seconds: int = DEFAULT_MINUTES * 60
    running: bool = True
    _last_tick: float = 0.0

    def __post_init__(self) -> None:
        self.remaining_seconds = self.interval_seconds
        self._last_tick = time.monotonic()

    def tick(self) -> bool:
        """更新倒计时，到零时返回 True（只返回一次）。"""
        now = time.monotonic()
        elapsed = int(now - self._last_tick)
        if elapsed:
            self._last_tick += elapsed
            if self.running:
                self.remaining_seconds = max(0, self.remaining_seconds - elapsed)
        if self.running and self.remaining_seconds == 0:
            self.running = False
            return True
        return False

    def toggle(self) -> None:
        now = time.monotonic()
        if self.running:
            self.tick()
        else:
            self._last_tick = now
        self.running = not self.running

    def reset(self, seconds: int | None = None) -> None:
        if seconds is not None:
            self.interval_seconds = seconds
        self.remaining_seconds = self.interval_seconds
        self.running = True
        self._last_tick = time.monotonic()


class Walker:
    """Canvas 上的矢量卡通小人；时间驱动，因此帧率变化不影响速度。"""

    def __init__(self, canvas: tk.Canvas, scale: float = 1.0, walking: bool = True):
        self.canvas = canvas
        self.scale = scale
        self.walking = walking
        self.started = time.monotonic()
        self.items: list[int] = []
        self.draw(0.0, 170.0)

    def draw(self, elapsed: float, x: float, ground: float = 183.0) -> None:
        for item in self.items:
            self.canvas.delete(item)
        self.items.clear()
        c = self.canvas
        s = self.scale
        phase = elapsed * 8.4 if self.walking else 0.25
        step = math.sin(phase) if self.walking else 0.0
        bob = abs(math.cos(phase)) * 3.0 if self.walking else math.sin(elapsed * 2) * 1.2
        y = ground - bob

        def oval(coords, **kwargs):
            self.items.append(c.create_oval(*coords, **kwargs))

        def line(coords, **kwargs):
            self.items.append(c.create_line(*coords, **kwargs))

        def poly(coords, **kwargs):
            self.items.append(c.create_polygon(*coords, **kwargs))

        # 地面、柔软的投影，以及走路时出现的小尘土。
        self.items.append(c.create_line(0, ground + 7, 360, ground + 7,
                                        fill="#DDE5D8", width=2))
        shadow_w = 29 - abs(step) * 4
        oval((x - shadow_w * s, ground + 1, x + shadow_w * s, ground + 10 * s),
             fill="#D3DDCE", outline="")
        if self.walking:
            for i in range(2):
                age = (elapsed * 1.7 + i * 0.5) % 1
                dx = x - (30 + age * 24) * s
                dy = ground - (4 + age * 10) * s
                r = (2.5 - age) * s
                oval((dx - r, dy - r, dx + r, dy + r), fill="#D8DFD0", outline="")

        # 腿和鞋：交错摆动，鞋底始终接近地面。
        for side in (-1, 1):
            swing = step * side
            hip_x, hip_y = x + side * 7 * s, y - 54 * s
            knee_x = hip_x + swing * 12 * s
            knee_y = hip_y + 28 * s
            foot_x = hip_x + swing * 23 * s
            foot_y = ground - max(0, swing * side) * 6 * s - 3 * s
            line((hip_x, hip_y, knee_x, knee_y, foot_x, foot_y),
                 fill="#344C48", width=max(2, round(10 * s)), capstyle=tk.ROUND,
                 joinstyle=tk.ROUND)
            line((foot_x - 4 * s, foot_y, foot_x + 10 * s, foot_y),
                 fill=INK, width=max(2, round(8 * s)), capstyle=tk.ROUND)
            line((foot_x + 1 * s, foot_y - 1 * s, foot_x + 9 * s, foot_y - 1 * s),
                 fill=WHITE, width=max(1, round(2 * s)), capstyle=tk.ROUND)

        # 后侧手臂，身体是微微前倾的。
        shoulder_x, shoulder_y = x - 7 * s, y - 115 * s
        arm_swing = -step * 16 * s
        line((shoulder_x, shoulder_y, x - 17 * s + arm_swing * 0.4,
              y - 91 * s, x - 11 * s + arm_swing, y - 73 * s),
             fill="#D77D5F", width=max(2, round(11 * s)), capstyle=tk.ROUND,
             joinstyle=tk.ROUND)
        hand_x, hand_y = x - 11 * s + arm_swing, y - 72 * s
        r = 5.5 * s
        oval((hand_x - r, hand_y - r, hand_x + r, hand_y + r),
             fill="#EDB18C", outline="")

        # 珊瑚色卫衣和薄荷绿小背包。
        r = 14 * s
        oval((x - 30 * s, y - 121 * s, x - 3 * s, y - 87 * s),
             fill="#799E80", outline="")
        line((x - 19 * s, y - 114 * s, x - 25 * s, y - 85 * s),
             fill="#63876B", width=max(1, round(4 * s)), capstyle=tk.ROUND)
        line((x - 11 * s, y - 118 * s, x - 9 * s, y - 61 * s,
              x + 14 * s, y - 60 * s, x + 12 * s, y - 117 * s),
             fill=CORAL, width=max(2, round(31 * s)), capstyle=tk.ROUND,
             joinstyle=tk.ROUND)
        line((x - 3 * s, y - 81 * s, x + 16 * s, y - 83 * s),
             fill="#D77458", width=max(1, round(2 * s)), capstyle=tk.ROUND)

        # 前侧手臂，摆向与对应的腿相反。
        hand_x = x + 15 * s + step * 18 * s
        hand_y = y - 78 * s - abs(step) * 5 * s
        line((x + 11 * s, y - 111 * s, x + 25 * s - step * 4 * s,
              y - 94 * s, hand_x, hand_y),
             fill=CORAL, width=max(2, round(12 * s)), capstyle=tk.ROUND,
             joinstyle=tk.ROUND)
        r = 5.5 * s
        oval((hand_x - r, hand_y - r, hand_x + r, hand_y + r),
             fill="#EDB18C", outline="")

        # 头、头发、耳朵，以及朝向右侧的笑脸。
        line((x + 2 * s, y - 130 * s, x + 3 * s, y - 116 * s),
             fill="#E5A17D", width=max(2, round(12 * s)))
        oval((x - 18 * s, y - 169 * s, x + 26 * s, y - 123 * s),
             fill="#F1BA94", outline="")
        self.items.append(c.create_arc(x - 20 * s, y - 176 * s, x + 26 * s,
                                      y - 129 * s, start=5, extent=190,
                                      style=tk.CHORD, fill="#3E3933", outline=""))
        poly((x - 17 * s, y - 147 * s, x - 14 * s, y - 159 * s,
              x - 3 * s, y - 153 * s, x + 7 * s, y - 158 * s,
              x + 20 * s, y - 149 * s, x + 13 * s, y - 141 * s,
              x - 5 * s, y - 146 * s), fill="#3E3933", outline="")
        oval((x - 20 * s, y - 147 * s, x - 10 * s, y - 136 * s),
             fill="#F1BA94", outline="")
        oval((x + 12 * s, y - 145 * s, x + 15 * s, y - 142 * s), fill=INK, outline="")
        self.items.append(c.create_arc(x + 8 * s, y - 140 * s, x + 20 * s,
                                      y - 132 * s, start=195, extent=90,
                                      style=tk.ARC, outline="#9C5B48", width=max(1, round(s))))
        oval((x + 3 * s, y - 139 * s, x + 10 * s, y - 135 * s),
             fill="#E99A80", outline="")

        if not self.walking:
            # 小憩时头顶有一枚轻轻浮动的叶子。
            leaf_y = y - 188 * s - math.sin(elapsed * 2) * 2
            oval((x + 28 * s, leaf_y, x + 39 * s, leaf_y + 10 * s),
                 fill="#87A888", outline="")


class FlatButton(tk.Label):
    """统一的鼠标、键盘和禁用状态按钮。"""

    def __init__(self, parent, text: str, command: Callable[[], None],
                 bg=GREEN, fg=WHITE, width=None, font_spec=None, padx=18, pady=11):
        super().__init__(parent, text=text, bg=bg, fg=fg, cursor="hand2",
                         font=font_spec or font(10, "bold"), padx=padx, pady=pady,
                         width=width, takefocus=True)
        self.command = command
        self.normal_bg = bg
        self.bind("<Enter>", lambda _e: self.configure(cursor="hand2"))
        self.bind("<ButtonRelease-1>", self._invoke)
        self.bind("<Return>", self._invoke)
        self.bind("<space>", self._invoke)

    def _invoke(self, _event=None):
        if self.command and str(self.cget("state")) != tk.DISABLED:
            self.command()
        return "break"


class WalkReminder:
    def __init__(self, root: tk.Tk, minutes: int = DEFAULT_MINUTES, test: bool = False):
        self.root = root
        self.clock = ReminderClock(minutes * 60)
        self.test = test
        self.alert: tk.Toplevel | None = None
        self.mini: tk.Toplevel | None = None
        self.alert_walker: Walker | None = None
        self.snooze_seconds = 5 * 60
        self.sound_enabled = tk.BooleanVar(value=True)
        self.topmost_enabled = tk.BooleanVar(value=True)
        self.auto_start_enabled = tk.BooleanVar(value=auto_start_enabled())
        self.interval_var = tk.IntVar(value=minutes)
        self.status_var = tk.StringVar(value="后台运行中")
        self.last_display = ""
        self.status_override: str | None = None
        self._closing = False
        self._was_minimized = False

        root.title("起来走走")
        root.withdraw()
        root.configure(bg=CREAM)
        root.resizable(False, False)
        root.protocol("WM_DELETE_WINDOW", self.quit)
        root.bind("<Unmap>", self._on_minimize)
        root.bind("<Map>", self._on_restore)
        self._set_icon()
        self._build_main()
        self._center_window(root, 440, 674)
        self.root.geometry("")
        self._tick()
        if test:
            root.after(350, self.show_alert)
        else:
            root.deiconify()

    def _set_icon(self):
        # 用 Tk 原生图元生成图标，不需要额外的图片文件。
        self.icon_image = tk.PhotoImage(width=32, height=32)
        self.icon_image.put(GREEN, to=(0, 0, 32, 32))
        for x, y, color, coords in (
            (16, 8, "#F1BA94", (11, 3, 21, 13)),
            (16, 18, CORAL, (10, 13, 22, 23)),
        ):
            pass
        for x, y, color, coords in (
            (16, 8, "#F1BA94", (11, 3, 21, 13)),
            (16, 18, CORAL, (10, 13, 22, 23)),
        ):
            pass
        # 简化的小脚印，任务栏中也清晰可辨。
        self.icon_image.put("#F1BA94", to=(13, 5, 20, 12))
        self.icon_image.put(WHITE, to=(10, 15, 17, 22))
        self.icon_image.put(WHITE, to=(18, 19, 25, 26))
        self.root.iconphoto(True, self.icon_image)

    def _build_main(self):
        main = tk.Frame(self.root, bg=CREAM, padx=28, pady=24)
        main.pack(fill=tk.BOTH, expand=True)

        header = tk.Frame(main, bg=CREAM)
        header.pack(fill=tk.X)
        brand = tk.Frame(header, bg=CREAM)
        brand.pack(side=tk.LEFT)
        tk.Label(brand, text="●", fg=GREEN, bg=CREAM,
                 font=("Segoe UI", 18)).pack(side=tk.LEFT, padx=(0, 9))
        tk.Label(brand, text="起来走走", font=font(14, "bold"), fg=INK,
                 bg=CREAM).pack(side=tk.LEFT)
        FlatButton(header, "×", self.quit, bg=CREAM, fg=MUTED,
                   font_spec=("Segoe UI", 17), padx=5, pady=0).pack(side=tk.RIGHT)

        tk.Label(main, text="给身体一点活动的间隙", font=font(10),
                 fg=MUTED, bg=CREAM).pack(anchor=tk.W, pady=(5, 22))

        self.hero = tk.Canvas(main, width=384, height=208, bg=PALE_GREEN,
                              highlightthickness=0, bd=0)
        self.hero.pack(fill=tk.X)
        self.hero.create_text(192, 29, text="生活不止眼前的屏幕", font=font(10),
                              fill=GREEN)
        self.hero.create_oval(91, 47, 291, 210, fill="#DCE8D7", outline="")
        self.hero.create_text(307, 69, text="✦", font=("Segoe UI", 14), fill="#94AE8D")
        self.hero.create_text(70, 121, text="·", font=("Segoe UI", 28), fill="#94AE8D")
        self.hero.create_text(317, 141, text="✦", font=("Segoe UI", 10), fill="#94AE8D")
        self.hero_walker = Walker(self.hero, scale=0.92, walking=False)

        self.status_label = tk.Label(main, textvariable=self.status_var, font=font(9),
                                     fg=GREEN, bg=CREAM)
        self.status_label.pack(pady=(19, 4))
        self.time_label = tk.Label(main, text="45:00", font=("Segoe UI", 42),
                                   fg=INK, bg=CREAM)
        self.time_label.pack()
        self.next_label = tk.Label(main, text="距离下一次起身活动", font=font(10),
                                   fg=MUTED, bg=CREAM)
        self.next_label.pack(pady=(1, 18))

        choices = tk.Frame(main, bg=CREAM)
        choices.pack()
        self.choice_buttons = {}
        for minutes in (15, 30, 45, 60):
            button = FlatButton(choices, f"{minutes} 分钟",
                                lambda m=minutes: self.set_interval(m),
                                bg=WHITE, fg=MUTED, font_spec=font(9),
                                padx=11, pady=7)
            button.pack(side=tk.LEFT, padx=3)
            self.choice_buttons[minutes] = button
        self._update_choices()

        self.toggle_button = FlatButton(main, "暂停计时", self.toggle_timer,
                                        bg=GREEN, fg=WHITE, width=22, pady=12)
        self.toggle_button.pack(pady=(19, 11))

        options = tk.Frame(main, bg=CREAM)
        options.pack()
        options.columnconfigure((0, 1, 2), weight=1, uniform="options")
        check_options = {"bg": CREAM, "activebackground": CREAM, "fg": MUTED,
                         "activeforeground": MUTED, "selectcolor": CREAM,
                         "font": font(9), "bd": 0, "highlightthickness": 0,
                         "cursor": "hand2", "anchor": tk.CENTER}
        tk.Checkbutton(options, text="提示音", variable=self.sound_enabled,
                       **check_options).grid(row=0, column=0, padx=4)
        tk.Checkbutton(options, text="窗口置顶", variable=self.topmost_enabled,
                       command=self._toggle_topmost,
                       **check_options).grid(row=0, column=1, padx=4)
        self.auto_start_check = tk.Checkbutton(
            options, text="开机启动", variable=self.auto_start_enabled,
            command=self._toggle_auto_start, **check_options)
        self.auto_start_check.grid(row=0, column=2, padx=4)

        tk.Label(main, text="最小化后，桌面右下角会保留倒计时小条",
                 font=font(8), fg="#9B9F97", bg=CREAM).pack(side=tk.BOTTOM)
        FlatButton(main, "预览提醒", self.show_alert, bg=CREAM, fg=MUTED,
                   font_spec=font(8), padx=6, pady=1).pack(side=tk.BOTTOM, pady=(0, 6))

    def _center_window(self, window, width, height):
        window.update_idletasks()
        x = max(0, (window.winfo_screenwidth() - width) // 2)
        y = max(0, (window.winfo_screenheight() - height) // 2 - 18)
        window.geometry(f"{width}x{height}+{x}+{y}")

    def _on_minimize(self, _event=None):
        if self.root.state() == "iconic" and not self._closing:
            self._was_minimized = True
            self.root.after(10, self._show_mini)

    def _on_restore(self, _event=None):
        if self._was_minimized and self.root.state() == "normal":
            self._was_minimized = False
            self._hide_mini()

    def _show_mini(self):
        if self._closing:
            return
        self.root.withdraw()
        if self.mini and self.mini.winfo_exists():
            self.mini.deiconify()
            return
        mini = tk.Toplevel(self.root)
        self.mini = mini
        mini.title("起来走走 · 倒计时")
        mini.overrideredirect(True)
        mini.attributes("-topmost", self.topmost_enabled.get())
        mini.configure(bg=GREEN)
        mini.geometry("226x62")
        mini.update_idletasks()
        x = mini.winfo_screenwidth() - 246
        y = mini.winfo_screenheight() - 136
        mini.geometry(f"+{max(0, x)}+{max(0, y)}")
        mini.bind("<Button-1>", self.restore_main)
        mini.bind("<Button-3>", self._mini_menu)
        mini.protocol("WM_DELETE_WINDOW", self.quit)
        dot = tk.Label(mini, text="●", bg=GREEN, fg="#A8C49D", font=("Segoe UI", 12))
        dot.place(x=16, y=18)
        text = tk.Label(mini, text="45:00", bg=GREEN, fg=WHITE,
                        font=("Segoe UI", 18, "bold"))
        text.place(x=44, y=12)
        self.mini_time = text
        hint = tk.Label(mini, text="起来走走  ›", bg=GREEN, fg="#D6E2D5", font=font(9))
        hint.place(x=137, y=20)
        for widget in (mini, dot, text, hint):
            widget.bind("<Button-1>", self.restore_main)
            widget.bind("<Button-3>", self._mini_menu)

    def _hide_mini(self):
        if self.mini and self.mini.winfo_exists():
            self.mini.withdraw()

    def _mini_menu(self, event):
        menu = tk.Menu(self.mini, tearoff=False, font=font(9))
        menu.add_command(label="打开起来走走", command=self.restore_main)
        menu.add_command(label="暂停 / 继续", command=self.toggle_timer)
        menu.add_separator()
        menu.add_command(label="退出", command=self.quit)
        menu.tk_popup(event.x_root, event.y_root)

    def restore_main(self, _event=None):
        if self._closing:
            return
        self._was_minimized = False
        self._hide_mini()
        self.root.deiconify()
        self.root.state("normal")
        self.root.lift()
        if self.alert and self.alert.winfo_exists():
            self.alert.lift()

    def _toggle_topmost(self):
        value = self.topmost_enabled.get()
        self.root.attributes("-topmost", value)
        if self.mini and self.mini.winfo_exists():
            self.mini.attributes("-topmost", value)
        if self.alert and self.alert.winfo_exists():
            self.alert.attributes("-topmost", value)

    def _toggle_auto_start(self):
        enabled = self.auto_start_enabled.get()
        try:
            set_auto_start(enabled)
        except OSError as exc:
            self.auto_start_enabled.set(not enabled)
            messagebox.showerror("设置开机自动运行",
                                 f"无法修改 Windows 启动项：{exc}\n请稍后重试。",
                                 parent=self.root)

    def set_interval(self, minutes: int):
        self.interval_var.set(minutes)
        self.clock.reset(minutes * 60)
        self.status_override = "计时已重新开始"
        self._update_choices()
        self._render_clock()
        # 如果提醒正在显示，修改间隔不会打断当前活动。
        if self.alert is None:
            self.status_var.set("计时已重新开始")

    def _update_choices(self):
        for minutes, button in self.choice_buttons.items():
            selected = minutes == self.interval_var.get()
            button.configure(bg=GREEN if selected else WHITE,
                             fg=WHITE if selected else MUTED)

    def toggle_timer(self):
        if self.alert and self.alert.winfo_exists():
            return
        self.clock.toggle()
        self.status_override = None
        self._render_clock()

    def _render_clock(self):
        remaining = max(0, self.clock.remaining_seconds)
        value = f"{remaining // 60:02d}:{remaining % 60:02d}"
        if value != self.last_display:
            self.last_display = value
            self.time_label.configure(text=value)
            if self.mini and self.mini.winfo_exists():
                self.mini_time.configure(text=value)
        if self.clock.running:
            self.status_var.set(self.status_override or "后台运行中")
            self.next_label.configure(text="距离下一次起身活动")
            self.toggle_button.configure(text="暂停计时", bg=GREEN)
        else:
            self.status_var.set("计时已暂停" if not self.alert else "该起身活动一下啦")
            self.next_label.configure(text="休息一下，准备好再继续")
            self.toggle_button.configure(text="继续计时", bg=CORAL)

    def remaining_is_default(self):
        return self.clock.remaining_seconds > self.clock.interval_seconds - 2

    @staticmethod
    def walker_x(elapsed: float) -> float:
        """小人从左侧走入，中央停留，然后继续走向右侧。"""
        if elapsed < 2.2:
            return -25 + (elapsed / 2.2) * 207
        if elapsed < 5.5:
            return 182 + math.sin((elapsed - 2.2) * 2.5) * 5
        return 182 + ((elapsed - 5.5) / 2.6) * 220


    def _tick(self):
        if self._closing:
            return
        if self.clock.tick():
            self.show_alert()
        self._render_clock()
        elapsed = time.monotonic() - self.hero_walker.started
        if self.root.state() == "normal":
            self.hero_walker.draw(elapsed, 178, ground=183)
        if self.alert and self.alert.winfo_exists() and self.alert_walker:
            a = self.alert_walker
            t = time.monotonic() - a.started
            a.draw(t, self.walker_x(t), ground=147)
        self.root.after(80, self._tick)

    def show_alert(self):
        if self._closing or (self.alert and self.alert.winfo_exists()):
            return
        if self.root.state() == "withdrawn":
            self.restore_main()
        self.clock.running = False
        alert = tk.Toplevel(self.root)
        self.alert = alert
        alert.title("起来走走 · 活动时间")
        alert.configure(bg=CREAM)
        alert.resizable(False, False)
        alert.iconphoto(True, self.icon_image)
        alert.attributes("-topmost", self.topmost_enabled.get())
        alert.protocol("WM_DELETE_WINDOW", self.snooze)
        self._center_window(alert, 450, 570)

        wrap = tk.Frame(alert, bg=CREAM, padx=32, pady=24)
        wrap.pack(fill=tk.BOTH, expand=True)
        tk.Label(wrap, text="起 身 时 间 到", font=font(9, "bold"), fg=GREEN,
                 bg=CREAM).pack(anchor=tk.W)
        tk.Label(wrap, text="起来走走吧！", font=font(25, "bold"), fg=INK,
                 bg=CREAM).pack(anchor=tk.W, pady=(11, 4))
        tk.Label(wrap, text="伸个懒腰，看看远处，让眼睛和身体都歇一歇。",
                 font=font(9), fg=MUTED, bg=CREAM).pack(anchor=tk.W)

        scene = tk.Canvas(wrap, width=386, height=163, bg=PALE_CORAL,
                          highlightthickness=0, bd=0)
        scene.pack(fill=tk.X, pady=(23, 20))
        scene.create_oval(56, 19, 293, 155, fill="#F4DDCD", outline="")
        scene.create_text(322, 38, text="✦", font=("Segoe UI", 14), fill="#D5B292")
        scene.create_text(42, 65, text="✦", font=("Segoe UI", 9), fill="#D5B292")
        self.alert_walker = Walker(scene, scale=0.76, walking=True)
        self.alert_walker.started = time.monotonic()

        tips = tk.Frame(wrap, bg=WHITE, padx=17, pady=13)
        tips.pack(fill=tk.X)
        tk.Label(tips, text="一杯水  ·  几步路  ·  20 秒远眺", font=font(10),
                 fg=GREEN, bg=WHITE).pack(anchor=tk.W)
        tk.Label(tips, text="不用剧烈运动，离开座位就很好。", font=font(8),
                 fg=MUTED, bg=WHITE).pack(anchor=tk.W, pady=(5, 0))

        buttons = tk.Frame(wrap, bg=CREAM)
        buttons.pack(fill=tk.X, pady=(20, 11))
        FlatButton(buttons, "我走完啦，重新计时", self.complete_walk,
                   bg=GREEN, fg=WHITE, padx=20, pady=12).pack(side=tk.LEFT)
        FlatButton(buttons, "5 分钟后再提醒", self.snooze,
                   bg=PALE_GREEN, fg=GREEN, padx=14, pady=12).pack(side=tk.RIGHT)
        self.alert_countdown = tk.Label(wrap, text="", font=font(8), fg="#9B9F97", bg=CREAM)
        self.alert_countdown.pack()
        self.alert_shown_at = time.monotonic()
        self._update_alert_countdown()
        alert.lift()
        alert.focus_force()
        if self.sound_enabled.get():
            self._play_chime()

    def _update_alert_countdown(self):
        if not self.alert or not self.alert.winfo_exists():
            return
        remaining = max(0, 120 - int(time.monotonic() - self.alert_shown_at))
        if remaining:
            self.alert_countdown.configure(text=f"{remaining} 秒后将为你重新计时，可以现在就走一小圈")
            self.alert.after(1000, self._update_alert_countdown)
        else:
            self.complete_walk()

    def _play_chime(self):
        if winsound is None:
            self.root.bell()
            return
        try:
            # MessageBeep 遵循 Windows 的系统声音设置，不需要额外音频文件。
            winsound.MessageBeep(winsound.MB_ICONASTERISK)
        except RuntimeError:
            pass

    def complete_walk(self):
        if self._closing:
            return
        if self.alert and self.alert.winfo_exists():
            self.alert.destroy()
        self.alert = None
        self.alert_walker = None
        self.clock.reset()
        self.status_override = "真棒！新一轮计时开始"
        self._render_clock()

    def snooze(self):
        if self._closing:
            return
        if self.alert and self.alert.winfo_exists():
            self.alert.destroy()
        self.alert = None
        self.alert_walker = None
        self.clock.reset(self.snooze_seconds)
        # 稍后提醒结束后，恢复到用户选择的间隔，而不是每 5 分钟提醒。
        self.clock.interval_seconds = self.interval_var.get() * 60
        self.status_override = "好的，5 分钟后再叫你"
        self._render_clock()

    def quit(self):
        if self._closing:
            return
        self._closing = True
        for window in (self.alert, self.mini):
            if window and window.winfo_exists():
                window.destroy()
        self.root.destroy()


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="起来走走：每 45 分钟提醒起身活动")
    parser.add_argument("--minutes", type=int, default=DEFAULT_MINUTES,
                        choices=(15, 30, 45, 60), help="提醒间隔，默认 45 分钟")
    parser.add_argument("--test", action="store_true", help="启动后立即显示提醒，便于预览")
    parser.add_argument("--smoke-test", action="store_true", help=argparse.SUPPRESS)
    return parser.parse_args(argv)


def acquire_single_instance():
    """同一个用户只运行一个实例，避免重复弹出多个提醒。"""
    if getattr(sys, "frozen", False):
        # 打包启动器先持有互斥体，子进程不会误把自己判断为重复实例。
        return -1
    try:
        mutex = ctypes.windll.kernel32.CreateMutexW(None, False, "Local\\WalkReminder_Desktop_45Minutes")
        if not mutex:
            return None
        if ctypes.windll.kernel32.GetLastError() == 183:  # ERROR_ALREADY_EXISTS
            ctypes.windll.kernel32.CloseHandle(mutex)
            return None
        return mutex
    except (AttributeError, OSError):
        return -1


def run_smoke_test(app: WalkReminder) -> None:
    """在真实 Tk 窗口上自动验收主要交互，并关闭程序。"""
    root = app.root
    results = []
    original_set_auto_start = globals()["set_auto_start"]
    fake_registry = {}

    def fake_set_auto_start(enabled):
        if enabled:
            fake_registry[STARTUP_VALUE_NAME] = startup_command()
        else:
            fake_registry.pop(STARTUP_VALUE_NAME, None)

    # 验收完整点击路径，但不改动测试电脑的真实开机启动项。
    globals()["set_auto_start"] = fake_set_auto_start
    root.protocol("WM_DELETE_WINDOW", lambda: finish(1))

    def finish(status=0):
        globals()["set_auto_start"] = original_set_auto_start
        root.smoke_status = status
        app.quit()

    def check(name, condition):
        results.append((name, bool(condition)))
        if not condition:
            raise AssertionError(name)

    def step_alert():
        try:
            check("默认45分钟", app.clock.interval_seconds == 2700)
            check("主窗口可见", root.state() == "normal")
            app.show_alert()
            root.update()
            check("提醒窗口创建", app.alert is not None and app.alert.winfo_exists())
            check("小人走入", WalkReminder.walker_x(2.2) > WalkReminder.walker_x(0))
            check("小人离开", WalkReminder.walker_x(8.1) > 380)
            app.snooze()
            check("稍后5分钟", app.clock.remaining_seconds == 300 and app.clock.running)
            app.complete_walk()
            check("恢复45分钟", app.clock.remaining_seconds == 2700 and app.clock.running)
            app.toggle_timer()
            remaining = app.clock.remaining_seconds
            check("暂停", not app.clock.running)
            app.toggle_timer()
            check("继续", app.clock.running and app.clock.remaining_seconds == remaining)
            app.set_interval(30)
            check("切换30分钟", app.clock.remaining_seconds == 1800)
            app.set_interval(45)
            root.iconify()
            root.after(200, step_mini)
        except Exception as exc:
            print(f"SMOKE FAIL: {type(exc).__name__}: {exc}", flush=True)
            finish(1)

    def step_mini():
        try:
            root.update()
            check("最小化小条", app.mini is not None and app.mini.winfo_viewable())
            app.restore_main()
            root.update()
            check("恢复主窗口", root.state() == "normal")
            check("小条隐藏", not app.mini.winfo_viewable())
            root.after(100, step_auto_start)
        except Exception as exc:
            print(f"SMOKE FAIL: {type(exc).__name__}: {exc}", flush=True)
            finish(1)

    def step_auto_start():
        try:
            check("启动选项未勾选", not app.auto_start_enabled.get())
            app.auto_start_check.invoke()
            check("开启开机启动", app.auto_start_enabled.get() and
                  fake_registry.get(STARTUP_VALUE_NAME) == startup_command())
            app.auto_start_check.invoke()
            check("取消开机启动", not app.auto_start_enabled.get() and not fake_registry)
            for name, passed in results:
                print(f"SMOKE {'PASS' if passed else 'FAIL'}: {name}", flush=True)
            print("SMOKE OK: all interaction checks passed", flush=True)
            finish()
        except Exception as exc:
            print(f"SMOKE FAIL: {type(exc).__name__}: {exc}", flush=True)
            finish(1)

    root.after(300, step_alert)


def main(argv=None):
    args = parse_args(argv)
    # 兼容部分旧版打包启动器忽略参数的情况，不影响正常双击启动。
    if os.environ.get("WALK_REMINDER_PREVIEW") == "1":
        args.test = True
    if os.environ.get("WALK_REMINDER_SMOKE_TEST") == "1":
        args.smoke_test = True
    instance_mutex = acquire_single_instance()
    if instance_mutex is None:
        return 0
    # 必须在 Tk 初始化前设置，避免 Windows 高分屏把窗口拉伸到屏幕之外。
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except (AttributeError, OSError):
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except (AttributeError, OSError):
            pass
    root = tk.Tk()
    try:
        scaling = ctypes.windll.user32.GetDpiForSystem() / 96
        if 1 <= scaling <= 3:
            root.tk.call("tk", "scaling", scaling * 4 / 3)
    except (AttributeError, OSError, tk.TclError):
        pass
    if args.smoke_test:
        # 在构造界面之前隔离真实启动项，避免验收产生系统副作用。
        original_auto_start_enabled = globals()["auto_start_enabled"]
        globals()["auto_start_enabled"] = lambda: False
        app = WalkReminder(root, minutes=args.minutes, test=args.test)
        globals()["auto_start_enabled"] = original_auto_start_enabled
        run_smoke_test(app)
    else:
        app = WalkReminder(root, minutes=args.minutes, test=args.test)
    root.mainloop()
    if getattr(root, "smoke_status", 0):
        return 1
    if isinstance(instance_mutex, int) and instance_mutex > 0:
        ctypes.windll.kernel32.CloseHandle(instance_mutex)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

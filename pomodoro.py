#!/usr/bin/env python3
"""
🍅 桌面番茄钟 — 基于 tkinter 的极简桌面计时器
零额外依赖，双击即可运行
"""

import tkinter as tk
import json
import os
import subprocess
import threading

# ── 配置路径 ──────────────────────────────────────────────
CONFIG_DIR = os.path.expanduser("~/.pomodoro")
CONFIG_PATH = os.path.join(CONFIG_DIR, "config.json")

# ── 默认配置 ──────────────────────────────────────────────
DEFAULT_CONFIG = {
    "work_duration": 25,          # 专注时长（分钟）
    "short_break": 5,             # 短休息（分钟）
    "long_break": 15,             # 长休息（分钟）
    "sessions_before_long": 4,    # 几个番茄后进入长休息
    "always_on_top": False,       # 窗口置顶
    "play_sound": True,           # 播放提示音
    "auto_start_break": True,     # 时间到后自动开始休息
}

# ── 颜色主题 ──────────────────────────────────────────────
class Theme:
    BG = "#FFF8F0"              # 暖白背景
    CARD = "#FFFFFF"            # 卡片白
    TEXT = "#2C3E50"            # 深蓝灰文字
    TEXT_SECONDARY = "#7F8C8D"  # 次要文字
    WORK = "#E74C3C"            # 番茄红
    WORK_LIGHT = "#FADBD8"      # 浅红
    SHORT_BREAK = "#27AE60"     # 休息绿
    SHORT_BREAK_LIGHT = "#D5F5E3"
    LONG_BREAK = "#2980B9"      # 长休蓝
    LONG_BREAK_LIGHT = "#D6EAF8"
    RING_BG = "#ECECEC"         # 进度环底色
    BTN_START = "#2ECC71"       # 开始按钮绿
    BTN_START_HOVER = "#27AE60"
    BTN_PAUSE = "#F39C12"       # 暂停按钮橙
    BTN_PAUSE_HOVER = "#E67E22"
    BTN_RESET = "#95A5A6"       # 重置按钮灰
    BTN_RESET_HOVER = "#7F8C8D"
    BTN_SKIP = "#BDC3C7"
    BTN_SKIP_HOVER = "#95A5A6"


# ── 主应用 ────────────────────────────────────────────────
class PomodoroApp:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("🍅 番茄钟")
        self.root.geometry("360x520")
        self.root.resizable(False, False)
        self.root.configure(bg=Theme.BG)

        # ── 加载配置 ──
        self.config = self.load_config()

        # ── 状态变量 ──
        self.phase = "WORK"           # WORK | SHORT_BREAK | LONG_BREAK
        self.state = "IDLE"           # IDLE | RUNNING | PAUSED
        self.remaining_seconds = self.config["work_duration"] * 60
        self.total_seconds = self.remaining_seconds
        self.completed_sessions = 0   # 已完成的番茄数（当前周期内）
        self.total_pomodoros = 0      # 历史总完成番茄数（从配置加载）

        # ── 构建 UI ──
        self.create_widgets()
        self.update_display()

        # ── 置顶设置 ──
        if self.config["always_on_top"]:
            self.root.attributes("-topmost", True)
            self.always_on_top_var.set(True)

        # ── 关闭窗口时保存配置 ──
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

        # ── 键盘快捷键 ──
        self.root.bind("<space>", lambda e: self.toggle_start_pause())
        self.root.bind("<KeyPress-r>", lambda e: self.reset())
        self.root.bind("<KeyPress-s>", lambda e: self.skip())
        # 防止 Space 触发按钮的默认点击行为
        for widget in [self.root]:
            widget.bind_class("Button", "<space>", lambda e: None)

        # 窗口获得焦点时确保键盘绑定生效
        self.root.focus_set()

    # ═══════════════════════════════════════════════════════
    #  配置管理
    # ═══════════════════════════════════════════════════════
    def load_config(self):
        os.makedirs(CONFIG_DIR, exist_ok=True)
        if os.path.exists(CONFIG_PATH):
            try:
                with open(CONFIG_PATH, "r") as f:
                    saved = json.load(f)
                    return {**DEFAULT_CONFIG, **saved}
            except Exception:
                pass
        return {**DEFAULT_CONFIG}

    def save_config(self):
        os.makedirs(CONFIG_DIR, exist_ok=True)
        try:
            with open(CONFIG_PATH, "w") as f:
                json.dump(self.config, f, indent=2, ensure_ascii=False)
        except Exception:
            pass

    # ═══════════════════════════════════════════════════════
    #  UI 构建
    # ═══════════════════════════════════════════════════════
    def create_widgets(self):
        # ── 主容器 ──
        main_frame = tk.Frame(self.root, bg=Theme.BG)
        main_frame.pack(fill="both", expand=True, padx=24, pady=16)

        # ── 标题 ──
        title = tk.Label(
            main_frame, text="🍅 番茄钟", font=("Helvetica Neue", 20, "bold"),
            fg=Theme.TEXT, bg=Theme.BG
        )
        title.pack(pady=(4, 2))

        # ── 阶段标签 ──
        self.phase_label = tk.Label(
            main_frame, text="准备开始", font=("Helvetica Neue", 13),
            fg=Theme.TEXT_SECONDARY, bg=Theme.BG
        )
        self.phase_label.pack(pady=(0, 10))

        # ── Canvas 圆形进度条 ──
        self.canvas_size = 260
        self.canvas = tk.Canvas(
            main_frame, width=self.canvas_size, height=self.canvas_size,
            bg=Theme.BG, highlightthickness=0
        )
        self.canvas.pack()

        # 进度环参数
        self.cx = self.canvas_size / 2
        self.cy = 135
        self.radius = 105
        self.ring_width = 10

        # 中央时间文字（在 canvas 上绘制）
        self.time_text_id = self.canvas.create_text(
            self.cx, self.cy, text="25:00",
            font=("Helvetica Neue", 48, "bold"),
            fill=Theme.TEXT
        )

        # ── 番茄计数 ──
        self.sessions_frame = tk.Frame(main_frame, bg=Theme.BG)
        self.sessions_frame.pack(pady=(10, 4))
        self.sessions_label = tk.Label(
            self.sessions_frame, text="", font=("Helvetica Neue", 16),
            fg=Theme.TEXT, bg=Theme.BG
        )
        self.sessions_label.pack()

        # ── 按钮行 ──
        btn_frame = tk.Frame(main_frame, bg=Theme.BG)
        btn_frame.pack(pady=(6, 0))

        self.start_pause_btn = tk.Button(
            btn_frame, text="▶  开 始", font=("Helvetica Neue", 13, "bold"),
            bg=Theme.BTN_START, fg="white", activebackground=Theme.BTN_START_HOVER,
            activeforeground="white", relief="flat", bd=0, padx=22, pady=8,
            cursor="pointinghand", command=self.toggle_start_pause
        )
        self.start_pause_btn.pack(side="left", padx=4)

        self.reset_btn = tk.Button(
            btn_frame, text="↺  重 置", font=("Helvetica Neue", 13),
            bg=Theme.BTN_RESET, fg="white", activebackground=Theme.BTN_RESET_HOVER,
            activeforeground="white", relief="flat", bd=0, padx=16, pady=8,
            cursor="pointinghand", command=self.reset
        )
        self.reset_btn.pack(side="left", padx=4)

        self.skip_btn = tk.Button(
            btn_frame, text="⏭  跳 过", font=("Helvetica Neue", 13),
            bg=Theme.BTN_SKIP, fg="white", activebackground=Theme.BTN_SKIP_HOVER,
            activeforeground="white", relief="flat", bd=0, padx=16, pady=8,
            cursor="pointinghand", command=self.skip
        )
        self.skip_btn.pack(side="left", padx=4)

        # ── 设置行 ──
        settings_frame = tk.Frame(main_frame, bg=Theme.BG)
        settings_frame.pack(pady=(14, 0))

        self.always_on_top_var = tk.BooleanVar(value=False)
        top_cb = tk.Checkbutton(
            settings_frame, text="窗口置顶", variable=self.always_on_top_var,
            font=("Helvetica Neue", 11), fg=Theme.TEXT_SECONDARY,
            bg=Theme.BG, activebackground=Theme.BG,
            selectcolor=Theme.BG, command=self.toggle_always_on_top
        )
        top_cb.pack(side="left", padx=4)

        self.play_sound_var = tk.BooleanVar(value=self.config["play_sound"])
        sound_cb = tk.Checkbutton(
            settings_frame, text="提示音", variable=self.play_sound_var,
            font=("Helvetica Neue", 11), fg=Theme.TEXT_SECONDARY,
            bg=Theme.BG, activebackground=Theme.BG,
            selectcolor=Theme.BG, command=self.toggle_sound
        )
        sound_cb.pack(side="left", padx=4)

        # ── 快捷键提示 ──
        shortcuts_hint = tk.Label(
            main_frame,
            text="␣ 开始/暂停    R 重置    S 跳过",
            font=("Helvetica Neue", 10),
            fg=Theme.BTN_SKIP, bg=Theme.BG
        )
        shortcuts_hint.pack(pady=(8, 0))

    # ═══════════════════════════════════════════════════════
    #  显示更新
    # ═══════════════════════════════════════════════════════
    def get_accent_color(self):
        """获取当前阶段的主题色"""
        if self.phase == "WORK":
            return Theme.WORK
        elif self.phase == "SHORT_BREAK":
            return Theme.SHORT_BREAK
        else:
            return Theme.LONG_BREAK

    def get_phase_text(self):
        if self.phase == "WORK":
            return "💼 专注工作中..."
        elif self.phase == "SHORT_BREAK":
            return "☕ 短休息 · 放松一下"
        else:
            return "🌴 长休息 · 好好放松"

    def update_display(self):
        """更新整个 UI 显示"""
        accent = self.get_accent_color()

        # ── 阶段标签 ──
        if self.state == "IDLE":
            label_text = "准备开始"
        elif self.state == "PAUSED":
            label_text = "⏸ 已暂停 — " + self.get_phase_text()
        else:
            label_text = self.get_phase_text()
        self.phase_label.config(text=label_text, fg=accent)

        # ── 进度环 ──
        self.draw_progress()

        # ── 按钮状态 ──
        if self.state == "RUNNING":
            self.start_pause_btn.config(
                text="⏸  暂 停", bg=Theme.BTN_PAUSE,
                activebackground=Theme.BTN_PAUSE_HOVER
            )
        else:
            self.start_pause_btn.config(
                text="▶  开 始", bg=Theme.BTN_START,
                activebackground=Theme.BTN_START_HOVER
            )

        # ── 番茄计数 ──
        current_sessions = self.completed_sessions % self.config["sessions_before_long"]
        self.sessions_label.config(text="🍅 " * current_sessions)

    def draw_progress(self):
        """绘制圆形进度条"""
        self.canvas.delete("ring")
        accent = self.get_accent_color()

        progress = self.remaining_seconds / self.total_seconds if self.total_seconds > 0 else 0

        # 背景环
        bbox = (
            self.cx - self.radius, self.cy - self.radius,
            self.cx + self.radius, self.cy + self.radius
        )
        self.canvas.create_oval(
            bbox, outline=Theme.RING_BG, width=self.ring_width,
            tags="ring"
        )

        # 进度环（从顶部 -90° 顺时针）
        if progress > 0:
            angle = 360 * progress
            # tkinter 的 arc 用角度：start=起始角度(向右为0,逆时针), extent=延伸角度(逆时针)
            # 我们希望从 12 点方向开始，顺时针填充
            start_angle = 90  # 12 点方向（从右侧逆时针 90 度）
            extent = -angle    # 顺时针（负方向）
            self.canvas.create_arc(
                bbox, start=start_angle, extent=extent,
                outline=accent, width=self.ring_width,
                style="arc", tags="ring"
            )

        # 中央时间文字
        mins = self.remaining_seconds // 60
        secs = self.remaining_seconds % 60
        time_str = f"{mins:02d}:{secs:02d}"
        self.canvas.itemconfig(self.time_text_id, text=time_str)

        # 在时间下方画一个小进度百分比
        self.canvas.delete("pct")
        pct_text = f"{int((1 - progress) * 100)}%"
        self.canvas.create_text(
            self.cx, self.cy + 48, text=pct_text,
            font=("Helvetica Neue", 12), fill=accent, tags="pct"
        )

    # ═══════════════════════════════════════════════════════
    #  计时器逻辑
    # ═══════════════════════════════════════════════════════
    def toggle_start_pause(self):
        if self.state == "RUNNING":
            self.pause()
        else:
            self.start()

    def start(self):
        """开始计时"""
        self.state = "RUNNING"
        self.update_display()
        self.tick()

    def pause(self):
        """暂停计时"""
        self.state = "PAUSED"
        self.update_display()

    def reset(self):
        """重置当前阶段"""
        self.state = "IDLE"
        self.remaining_seconds = self.total_seconds
        self.update_display()

    def skip(self):
        """跳过当前阶段，进入下一阶段"""
        self.state = "IDLE"
        self.switch_phase()

    def tick(self):
        """每秒回调，更新倒计时"""
        if self.state != "RUNNING":
            return

        if self.remaining_seconds > 0:
            self.remaining_seconds -= 1
            self.update_display()
            self.root.after(1000, self.tick)
        else:
            # 计时结束
            self.on_timer_finished()

    def on_timer_finished(self):
        """计时结束处理"""
        self.state = "IDLE"

        # 播放通知
        self.send_notification()

        # 如果是工作阶段，增加番茄计数
        if self.phase == "WORK":
            self.completed_sessions += 1
            self.total_pomodoros += 1

        # 切换到下一阶段
        self.switch_phase()

    def switch_phase(self):
        """切换到下一个阶段"""
        if self.phase == "WORK":
            # 工作结束 → 判断短休还是长休
            if self.completed_sessions > 0 and self.completed_sessions % self.config["sessions_before_long"] == 0:
                self.phase = "LONG_BREAK"
                self.total_seconds = self.config["long_break"] * 60
            else:
                self.phase = "SHORT_BREAK"
                self.total_seconds = self.config["short_break"] * 60
            # 自动开始休息
            if self.config["auto_start_break"]:
                self.remaining_seconds = self.total_seconds
                self.update_display()
                self.start()
                return
        else:
            # 休息结束 → 进入工作
            self.phase = "WORK"
            self.total_seconds = self.config["work_duration"] * 60

        self.remaining_seconds = self.total_seconds
        self.update_display()

    # ═══════════════════════════════════════════════════════
    #  通知 & 音效
    # ═══════════════════════════════════════════════════════
    def send_notification(self):
        """发送 macOS 系统通知 + 播放音效"""
        if self.phase == "WORK":
            title = "🍅 番茄钟 — 时间到！"
            message = "专注阶段结束，该休息一下了 ☕"
        elif self.phase == "SHORT_BREAK":
            title = "☕ 休息结束"
            message = "短休息结束，准备开始新的番茄吧！💪"
        else:
            title = "🌴 长休息结束"
            message = "休息好了吗？让我们继续加油！🚀"

        # macOS 原生通知
        threading.Thread(target=self._send_macos_notification, args=(title, message), daemon=True).start()

        # 播放音效
        if self.config["play_sound"]:
            threading.Thread(target=self._play_sound, daemon=True).start()

    @staticmethod
    def _send_macos_notification(title, message):
        """通过 osascript 发送 macOS 通知"""
        script = f'''
        display notification "{message}" with title "{title}" sound name "Glass"
        '''
        try:
            subprocess.run(
                ["osascript", "-e", script],
                capture_output=True, timeout=5
            )
        except Exception:
            pass

    @staticmethod
    def _play_sound():
        """播放系统提示音"""
        try:
            # 使用 macOS 内置提示音
            subprocess.run(["afplay", "/System/Library/Sounds/Glass.aiff"], timeout=5)
        except Exception:
            try:
                # 备选：用 osascript 让系统响铃
                subprocess.run(["osascript", "-e", "beep"], timeout=5)
            except Exception:
                pass

    # ═══════════════════════════════════════════════════════
    #  设置回调
    # ═══════════════════════════════════════════════════════
    def toggle_always_on_top(self):
        on_top = self.always_on_top_var.get()
        self.root.attributes("-topmost", on_top)
        self.config["always_on_top"] = on_top
        self.save_config()

    def toggle_sound(self):
        self.config["play_sound"] = self.play_sound_var.get()
        self.save_config()

    # ═══════════════════════════════════════════════════════
    #  生命周期
    # ═══════════════════════════════════════════════════════
    def on_close(self):
        """关闭窗口时保存状态"""
        self.config["always_on_top"] = self.always_on_top_var.get()
        self.config["play_sound"] = self.play_sound_var.get()
        self.save_config()
        self.root.destroy()

    def run(self):
        self.root.mainloop()


# ── 入口 ──────────────────────────────────────────────────
if __name__ == "__main__":
    app = PomodoroApp()
    app.run()

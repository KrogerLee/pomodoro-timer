"""
Desktop Pomodoro Timer — 桌面番茄钟
一个基于 PyQt5 的桌面番茄钟应用，支持系统托盘、圆形进度环和三种计时模式。
"""

import sys
import time
import json
import os

from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QSystemTrayIcon, QMenu, QAction,
    QStackedLayout, QInputDialog, QSizePolicy,
)
from PyQt5.QtCore import Qt, QTimer, QRectF, QPointF
from PyQt5.QtGui import (
    QPainter, QPen, QColor, QFont, QBrush,
    QFontDatabase, QIcon, QPixmap, QPainterPath,
    QConicalGradient, QPalette,
)

# ═══════════════════════════════════════════════════════════════════════════════
# 主题配色
# ═══════════════════════════════════════════════════════════════════════════════
C = {
    "bg":            "#1a1b2e",   # 主背景色（深蓝黑）
    "card":          "#232541",   # 卡片/按钮默认背景
    "accent_work":   "#ff6b6b",   # 专注模式强调色（红色）
    "accent_short":  "#51cf66",   # 短休息强调色（绿色）
    "accent_long":   "#339af0",   # 长休息强调色（蓝色）
    "fg":            "#e8e8f0",   # 主文字颜色（浅灰白）
    "fg_dim":        "#8888a0",   # 次要文字颜色
    "fg_dimmer":     "#555570",   # 更淡的文字颜色
    "ring_bg":       "#1e2040",   # 进度环背景色
}

# 三种模式的元数据：显示标签、强调色、按钮文字
MODE_META = {
    "work":       {"label": "专注时间",  "accent": C["accent_work"],  "btn": "专注"},
    "short_break": {"label": "短休息",    "accent": C["accent_short"], "btn": "短休"},
    "long_break":  {"label": "长休息",    "accent": C["accent_long"],  "btn": "长休"},
}

# 每种模式的默认时长（分钟）
DEFAULTS = {"work": 25, "short_break": 5, "long_break": 15}
LONG_BREAK_EVERY = 4  # 每完成 N 个番茄钟，进入一次长休息


# ═══════════════════════════════════════════════════════════════════════════════
# 圆形进度环组件（QWidget 子类）
# ═══════════════════════════════════════════════════════════════════════════════
class TimerCanvas(QWidget):
    """
    自定义画布组件，负责绘制：
    1. 背景圆环（灰色）
    2. 前景进度弧（渐变色，按剩余时间比例绘制）
    3. 中央倒计时文字（MM:SS 格式）
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(300, 300)
        self.setMaximumSize(500, 500)
        self._ratio = 1.0      # 进度比例：1.0 = 满（时间未开始），0.0 = 空（时间到）
        self._mode = "work"    # 当前模式，用于取对应的强调色

    def set_ratio(self, v):
        """设置进度环比例，范围 0.0 ~ 1.0，并触发重绘"""
        self._ratio = max(0.0, min(1.0, v))
        self.update()

    def set_mode(self, m):
        """设置当前模式，以便 paintEvent 使用正确的颜色"""
        self._mode = m

    def paintEvent(self, event):
        """
        Qt 的绘制事件回调。
        每次需要重绘时自动调用（通过 self.update() 触发）。
        """
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)  # 开启抗锯齿，让圆环更平滑

        # 计算圆环的尺寸和位置（居中、留边距）
        side = min(self.width(), self.height())
        margin = 20
        dia = side - 2 * margin
        rect = QRectF(
            (self.width() - dia) / 2,
            (self.height() - dia) / 2,
            dia, dia,
        )
        pw = 10  # 画笔宽度（即圆环粗细）

        # ── 先画背景圆环（灰色，完整一圈） ──
        p.setPen(QPen(QColor(C["ring_bg"]), pw, Qt.SolidLine, Qt.RoundCap))
        p.setBrush(Qt.NoBrush)
        p.drawArc(rect, 0, 360 * 16)  # 360度 * 16（Qt 的角度单位是 1/16 度）

        # ── 再画前景进度弧（渐变色，从顶部顺时针减少） ──
        accent = MODE_META[self._mode]["accent"]
        color = QColor(accent)
        # 创建圆锥渐变，从圆环中心开始，起始角度 90 度（即顶部）
        grad = QConicalGradient(rect.center(), 90)
        grad.setColorAt(0.0, color.lighter(130))  # 起点颜色（更亮）
        grad.setColorAt(1.0, color)                # 终点颜色
        p.setPen(QPen(grad, pw, Qt.SolidLine, Qt.RoundCap))
        span = int(360 * 16 * self._ratio)  # 根据进度比例计算弧长
        if span > 0:
            # 从 90 度（顶部）开始，逆时针绘制
            p.drawArc(rect, 90 * 16, -span)

        # ── 绘制中央时间文字 ──
        p.setPen(QColor(C["fg"]))
        minutes = int(self._parent_time) // 60 if hasattr(self, '_parent_time') else 0
        seconds = int(self._parent_time) % 60 if hasattr(self, '_parent_time') else 0
        text = f"{minutes:02d}:{seconds:02d}"

        font = QFont("Segoe UI, Microsoft YaHei", 48, QFont.Bold)
        p.setFont(font)
        p.drawText(rect, Qt.AlignCenter, text)

        p.end()


# ═══════════════════════════════════════════════════════════════════════════════
# 主窗口
# ═══════════════════════════════════════════════════════════════════════════════
class PomodoroTimer(QMainWindow):
    """
    主窗口管理所有 UI 组件、定时器、系统托盘和状态逻辑。
    整个番茄钟的核心控制器。
    """

    def __init__(self):
        super().__init__()
        self.setWindowTitle("番茄钟")
        self.setFixedSize(420, 620)

        self._init_state()    # 初始化计时状态
        self._build_ui()      # 创建界面组件
        self._setup_tray()    # 设置系统托盘
        self._setup_timers()  # 创建 Qt 定时器
        self._apply_theme()   # 应用样式表
        self._sync_ui()       # 同步界面状态

    # ── 状态初始化 ──────────────────────────────────────────────────────────
    def _init_state(self):
        """
        初始化所有计时相关的变量：
        - minutes: 每种模式的可编辑时长（分钟）
        - mode: 当前模式
        - remaining: 剩余秒数
        - total: 总秒数（用于计算进度比例）
        - running: 是否正在计时
        - pomo_done: 今日完成的番茄数
        - start_epoch: 本次开始计时的时间戳
        """
        cfg = dict(DEFAULTS)
        self.minutes = cfg
        self.mode = "work"
        self.remaining = cfg["work"] * 60
        self.total = cfg["work"] * 60
        self.running = False
        self.pomo_done = 0
        self.start_epoch = 0.0

    # ── 构建 UI ──────────────────────────────────────────────────────────────
    def _build_ui(self):
        """
        构建整个界面布局，从上到下依次为：
        1. 标题（如"专注时间"）
        2. 今日完成数
        3. 圆形进度环（TimerCanvas）
        4. 状态提示文字
        5. 模式切换按钮（专注/短休/长休）
        6. 开始暂停按钮 + 重置按钮
        7. 设置行（修改各模式时长）
        """
        root = QWidget()
        self.setCentralWidget(root)
        vl = QVBoxLayout(root)
        vl.setContentsMargins(24, 16, 24, 16)
        vl.setSpacing(0)

        # --- 标题 ---
        self.title_lbl = QLabel(MODE_META["work"]["label"])
        self.title_lbl.setAlignment(Qt.AlignCenter)
        self.title_lbl.setStyleSheet(f"font-size:20px; font-weight:bold; color:{C['fg_dim']};")
        vl.addWidget(self.title_lbl)

        # --- 今日完成数 ---
        self.session_lbl = QLabel("今日完成: 0 个番茄")
        self.session_lbl.setAlignment(Qt.AlignCenter)
        self.session_lbl.setStyleSheet(f"font-size:13px; color:{C['fg_dimmer']};")
        vl.addWidget(self.session_lbl)

        vl.addSpacing(10)

        # --- 圆形进度环 ---
        self.canvas = TimerCanvas()
        self.canvas._parent_time = self.remaining  # 将剩余时间传给画布用于显示
        vl.addWidget(self.canvas, 0, Qt.AlignCenter)

        vl.addSpacing(8)

        # --- 状态提示 ---
        self.status_lbl = QLabel("点击「开始」进入专注")
        self.status_lbl.setAlignment(Qt.AlignCenter)
        self.status_lbl.setStyleSheet(f"font-size:14px; color:{C['fg_dim']};")
        vl.addWidget(self.status_lbl)

        vl.addSpacing(12)

        # --- 模式切换按钮（专注 / 短休 / 长休） ---
        modes = [("work", "专注"), ("short_break", "短休"), ("long_break", "长休")]
        hl = QHBoxLayout()
        hl.setSpacing(8)
        self.mode_btns = {}
        for key, label in modes:
            b = QPushButton(label)
            b.setCheckable(True)      # 可选中状态，类似 radio button
            b.setFixedHeight(34)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda checked, k=key: self._switch_mode(k))
            self.mode_btns[key] = b
            hl.addWidget(b)
        self.mode_btns["work"].setChecked(True)
        vl.addLayout(hl)

        vl.addSpacing(18)

        # --- 控制按钮行（开始/暂停 + 重置） ---
        hl2 = QHBoxLayout()
        hl2.setSpacing(12)

        self.start_btn = QPushButton("▶  开始")
        self.start_btn.setObjectName("startBtn")
        self.start_btn.setFixedSize(180, 50)
        self.start_btn.setCursor(Qt.PointingHandCursor)
        self.start_btn.clicked.connect(self._toggle)

        self.reset_btn = QPushButton("↺")
        self.reset_btn.setFixedSize(50, 50)
        self.reset_btn.setCursor(Qt.PointingHandCursor)
        self.reset_btn.clicked.connect(self._reset)

        hl2.addStretch()
        hl2.addWidget(self.start_btn)
        hl2.addWidget(self.reset_btn)
        hl2.addStretch()
        vl.addLayout(hl2)

        vl.addStretch()

        # --- 设置行（齿轮图标 + 三个时长数字按钮） ---
        hl3 = QHBoxLayout()
        hl3.setSpacing(4)
        hl3.addWidget(QLabel("⚙ "))
        for key, label in [("work", "专注"), ("short_break", "短休"), ("long_break", "长休")]:
            b = QPushButton(str(self.minutes[key]))
            b.setFixedSize(34, 26)
            b.setCursor(Qt.PointingHandCursor)
            # 点击后弹出数字输入框修改时长
            b.clicked.connect(lambda checked, k=key, btn_ref=b: self._edit_minutes(k, btn_ref))
            hl3.addWidget(b)
            self.mode_btns[key]._min_btn = b  # 把按钮引用存到对应的 mode 按钮上，方便后续更新文字
        hl3.addStretch()
        vl.addLayout(hl3)

    # ── 应用样式表（主题） ────────────────────────────────────────────────────
    def _apply_theme(self):
        """通过 Qt 样式表（QSS）设置全局主题：背景色、字体、按钮样式等"""
        self.setStyleSheet(f"""
            QMainWindow, QWidget {{ background:{C["bg"]}; color:{C["fg"]}; font:14px "Segoe UI","Microsoft YaHei",sans-serif; }}
            QPushButton {{
                border:none; border-radius:10px; padding:6px 14px; font-size:13px; font-weight:bold;
                background:{C["card"]}; color:{C["fg_dim"]};
            }}
            QPushButton:hover {{ background:#2a2d4a; }}
            QPushButton:checked {{
                background:{C["accent_work"]}; color:#fff;
            }}
            QPushButton#startBtn {{
                border-radius:25px; font-size:18px; font-weight:bold;
                background:{C["accent_work"]}; color:#fff;
            }}
            QPushButton#startBtn:hover {{ background:#ff5252; }}
        """)

    # ── 系统托盘 ────────────────────────────────────────────────────────────
    def _setup_tray(self):
        """
        配置系统托盘图标：
        - 右键菜单：显示窗口、开始/暂停、退出
        - 双击托盘图标：显示窗口
        - 关闭窗口时自动隐藏到托盘
        """
        self.tray = QSystemTrayIcon(self)
        # 创建一个纯色图标（32x32 红色方块）
        pm = QPixmap(32, 32)
        pm.fill(QColor(C["accent_work"]))
        self.tray.setIcon(QIcon(pm))
        self.tray.setToolTip("番茄钟")

        # 右键菜单
        m = QMenu()
        m.addAction("显示窗口", self.show_normal)
        self.tray_act = QAction("开始", self)
        self.tray_act.triggered.connect(self._toggle)
        m.addAction(self.tray_act)
        m.addSeparator()
        m.addAction("退出", QApplication.quit)
        self.tray.setContextMenu(m)

        # 双击托盘图标显示窗口
        self.tray.activated.connect(
            lambda r: self.show_normal() if r == QSystemTrayIcon.DoubleClick else None
        )
        self.tray.show()

    def show_normal(self):
        """将窗口显示到最前面"""
        self.show()
        self.raise_()
        self.activateWindow()

    # ── Qt 定时器 ──────────────────────────────────────────────────────────
    def _setup_timers(self):
        """
        创建两个 Qt 定时器：
        - tick_timer: 每 100ms 触发一次，更新倒计时显示
        - blink_timer: 每 500ms 触发一次，用于完成时托盘图标闪烁
        """
        self.tick_timer = QTimer(self)
        self.tick_timer.setInterval(100)  # 100ms 间隔，实现流畅的秒数倒计时
        self.tick_timer.timeout.connect(self._tick)

        self.blink_timer = QTimer(self)
        self.blink_timer.setInterval(500)
        self.blink_timer.timeout.connect(self._blink)
        self._blink_ct = 0  # 闪烁计数器

    # ── 定时器回调 ──────────────────────────────────────────────────────────
    def _tick(self):
        """
        每次 tick 的回调（每 100ms 执行一次）：
        1. 根据开始时间戳计算剩余时间
        2. 更新显示
        3. 如果剩余时间 <= 0，触发完成逻辑
        """
        self.remaining = max(0, self.total - (time.time() - self.start_epoch))
        self._update_display()
        if self.remaining <= 0:
            self._complete()

    def _blink(self):
        """
        闪烁托盘图标：红色和背景色交替显示。
        闪烁 10 次后停止，恢复为红色图标。
        """
        self._blink_ct += 1
        visible = self._blink_ct % 2 == 0
        pm = QPixmap(32, 32)
        pm.fill(QColor(C["accent_work"]) if visible else QColor(C["bg"]))
        self.tray.setIcon(QIcon(pm))
        if self._blink_ct > 10:  # 闪烁 5 个来回后停止
            self.blink_timer.stop()
            pm.fill(QColor(C["accent_work"]))
            self.tray.setIcon(QIcon(pm))

    # ── 显示更新 ───────────────────────────────────────────────────────────
    def _update_display(self):
        """更新画布上的剩余时间和进度环比例，以及窗口标题"""
        self.canvas._parent_time = self.remaining
        self.canvas.set_ratio(self.remaining / self.total if self.total else 0)
        m, s = divmod(int(self.remaining), 60)
        self.setWindowTitle(f"🍅 {m:02d}:{s:02d} — 番茄钟" if self.running else "番茄钟")

    def _sync_ui(self):
        """
        同步所有 UI 组件的状态与当前模式保持一致：
        - 模式按钮的选中状态和高亮色
        - 开始/暂停按钮文字切换
        - 标题文字更新
        - 时长数字按钮文字更新
        """
        for key, btn in self.mode_btns.items():
            btn.setChecked(key == self.mode)
            btn.setEnabled(not self.running)  # 计时中禁止切换模式
            accent = MODE_META[key]["accent"]
            if key == self.mode and not self.running:
                btn.setStyleSheet(f"QPushButton{{background:{accent};color:#fff;border-radius:10px;}}")
            else:
                btn.setStyleSheet("")

        # 开始按钮文字在"开始"和"暂停"之间切换
        self.start_btn.setText(["▶  开始", "⏸  暂停"][self.running])
        self.tray_act.setText(["开始", "暂停"][self.running])

        m = MODE_META[self.mode]
        self.title_lbl.setText(m["label"])
        self.canvas.set_mode(self.mode)

        # 更新设置行中的时长数字
        for k, btn in self.mode_btns.items():
            btn._min_btn.setText(str(self.minutes[k]))

    # ── 用户操作 ───────────────────────────────────────────────────────────
    def _toggle(self):
        """开始/暂停切换按钮"""
        if self.running:
            self._pause()
        else:
            self._start()

    def _start(self):
        """开始计时：记录开始时间戳，启动 tick 定时器"""
        if self.remaining <= 0:
            self._reload_current()  # 如果剩余时间为 0，重新加载当前模式的完整时长
        self.running = True
        # 计算开始时间戳 = 当前时间 - 已消耗的时间（用于暂停后恢复）
        self.start_epoch = time.time() - (self.total - self.remaining)
        self.tick_timer.start()
        self._sync_ui()
        self.status_lbl.setText("⏳ 专注中…" if self.mode == "work" else "☕ 休息中…")

    def _pause(self):
        """暂停计时：停止 tick 定时器，保存当前剩余时间"""
        self.running = False
        self.tick_timer.stop()
        self.total = self.remaining  # 更新总时长为剩余时间（下次恢复时以此为基准）
        self._sync_ui()
        self.status_lbl.setText("⏸ 已暂停")

    def _reset(self):
        """重置当前模式到完整时长"""
        self.running = False
        self.tick_timer.stop()
        self.blink_timer.stop()
        self._reload_current()
        self._sync_ui()
        self.status_lbl.setText("已重置，点击开始")

    def _reload_current(self):
        """将当前模式的剩余时间和总时长重新设为完整值"""
        self.remaining = self.minutes[self.mode] * 60
        self.total = self.remaining
        self._update_display()

    def _switch_mode(self, mode):
        """切换模式（专注/短休/长休），仅允许在非计时状态下切换"""
        if self.running:
            return
        self.mode = mode
        self._reload_current()
        self._sync_ui()
        self.status_lbl.setText(f"准备{MODE_META[mode]['label']}")

    # ── 完成回调 ───────────────────────────────────────────────────────────
    def _complete(self):
        """
        一个计时周期完成时调用：
        - 停止 tick 定时器
        - 如果是专注完成：番茄数 +1，自动切换到休息模式（每 4 个番茄后长休息）
        - 如果是休息完成：自动切换到专注模式
        - 托盘图标闪烁
        - 弹出系统通知 + 系统提示音
        """
        self.running = False
        self.tick_timer.stop()

        if self.mode == "work":
            # 专注完成 → 进入休息
            self.pomo_done += 1
            self.session_lbl.setText(f"今日完成: {self.pomo_done} 个番茄")
            self._notify("🍅 番茄时间到！", "干得不错，休息一下吧！")
            # 每完成 LONG_BREAK_EVERY 个番茄，进入长休息，否则短休息
            nxt = "long_break" if self.pomo_done % LONG_BREAK_EVERY == 0 else "short_break"
            self._switch_mode(nxt)
            self.status_lbl.setText("🎉 长休息！" if nxt == "long_break" else "☕ 短休息")
        else:
            # 休息完成 → 进入专注
            self._notify("☕ 休息结束", "回来继续专注吧！")
            self._switch_mode("work")
            self.status_lbl.setText("继续专注！")

        # 开始闪烁托盘图标
        self._blink_ct = 0
        self.blink_timer.start()

    def _notify(self, title, msg):
        """弹出系统通知并播放提示音"""
        self.show_normal()  # 把窗口显示到前台
        self.tray.showMessage(title, msg, QSystemTrayIcon.Information, 5000)
        try:
            import winsound
            winsound.MessageBeep(winsound.MB_ICONEXCLAMATION)  # Windows 系统提示音
        except Exception:
            pass

    # ── 时长设置 ───────────────────────────────────────────────────────────
    def _edit_minutes(self, key, btn):
        """
        弹出数字输入框，修改指定模式的时长（分钟）。
        如果当前正在显示该模式且未计时，立即生效。
        """
        cur = self.minutes[key]
        val, ok = QInputDialog.getInt(
            self, f"设置{MODE_META[key]['btn']}时间",
            f"{MODE_META[key]['btn']}时间（分钟）:", cur, 1, 120, 1
        )
        if ok:
            self.minutes[key] = val
            btn.setText(str(val))
            if key == self.mode and not self.running:
                self._reload_current()
                self._update_display()

    # ── 窗口关闭事件 ───────────────────────────────────────────────────────
    def closeEvent(self, e):
        """
        重写窗口关闭事件：点击关闭按钮时不是退出程序，
        而是隐藏到系统托盘，后台继续运行。
        """
        e.ignore()  # 忽略关闭事件，阻止窗口真正销毁
        self.hide()
        self.tray.showMessage("番茄钟", "已最小化到系统托盘", QSystemTrayIcon.Information, 2000)


# ═══════════════════════════════════════════════════════════════════════════════
# 程序入口
# ═══════════════════════════════════════════════════════════════════════════════
def main():
    """
    程序入口函数：
    1. 配置高 DPI 缩放策略（适应高分辨率屏幕）
    2. 创建 QApplication
    3. 设置关闭最后一个窗口时不退出（因为要隐藏到托盘）
    4. 创建并显示主窗口
    5. 进入事件循环
    """
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)  # 关闭窗口不退出，隐藏到托盘
    w = PomodoroTimer()
    w.show()
    sys.exit(app.exec_())  # 进入 Qt 事件循环


if __name__ == "__main__":
    main()

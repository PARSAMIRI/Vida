"""موتور انیمیشنِ هم‌گام با رفرش ریتِ مانیتور.

چرا لازم است؟
    کلاس‌های انیمیشنِ خودِ Qt (QPropertyAnimation / QVariantAnimation / ...) همگی از یک
    تایمرِ داخلیِ ثابت (هر ۱۶ میلی‌ثانیه ≈ ۶۰ بار در ثانیه) تغذیه می‌شوند و راهی در PySide6
    برای عوض‌کردنش نیست. روی مانیتور ۱۲۰/۱۴۴/۲۴۰ هرتز، انیمیشن‌ها همچنان با ۶۰ فریم
    اجرا می‌شوند و فریم‌ها هم با vsync هم‌فاز نیستند، پس لرزش (judder) دارند.

چه می‌کند؟
    • FrameClock: یک ساعتِ مرکزی که هر بار که مانیتور یک فریم نمایش می‌دهد یک «تیک» می‌زند.
        - ویندوز: یک ترد کوچک با DwmFlush() (تا vsync بعدیِ DWM بلاک می‌شود) و تیک را به
          ترد اصلی می‌فرستد. بنابراین سرعتِ تیک دقیقاً برابر رفرش ریتِ مانیتور است
          (۶۰، ۷۵، ۱۲۰، ۱۴۴، ۱۶۵، ۲۴۰ ...) و با آن هم‌فاز است.
        - سایر سیستم‌ها (یا اگر DwmFlush کار نکرد): QTimer دقیق با فاصله‌ی ۱/refreshRate.
      ساعت فقط وقتی انیمیشنی در جریان است روشن است؛ در حالت بیکار هیچ هزینه‌ای ندارد.
    • VariantAnimation / PropertyAnimation: جایگزین‌های هم‌امضا با کلاس‌های Qt. پیشرفتِ هر
      انیمیشن از «زمانِ واقعی» محاسبه می‌شود، نه از شمارش فریم؛ پس مدت‌زمان‌ها دقیق
      می‌مانند و اگر فریمی افتاد، انیمیشن عقب نمی‌ماند.

نکته: هر دو کلاس فقط زیرمجموعه‌ی API مورد نیاز ویدا را دارند
    (setStartValue / setEndValue / setDuration / setEasingCurve / setLoopCount / setDelay /
    start / stop / pause / resume / state / currentValue + سیگنال‌های valueChanged و finished).
"""

from __future__ import annotations

import sys
import threading
import time

from PySide6.QtCore import (
    QCoreApplication, QEasingCurve, QObject, QPoint, QPointF, QRect, QRectF, QTimer, Qt, Signal,
)
from PySide6.QtGui import QColor, QGuiApplication


# ---------------------------------------------------------------- منبع vsync
def _dwm_flush_factory():
    """ویندوز: تابعِ DwmFlush را برمی‌گرداند (تا فریمِ بعدیِ کامپوزیتور بلاک می‌شود). جاهای دیگر None."""
    if sys.platform != "win32":
        return None
    try:
        import ctypes
        flush = ctypes.windll.dwmapi.DwmFlush
        flush.restype = ctypes.c_long
        flush.argtypes = []
        return flush
    except Exception:
        return None


class _VsyncThread(threading.Thread):
    """ترد پس‌زمینه: منتظر vsync می‌ماند و برای هر فریم به ساعت خبر می‌دهد.

    فقط وقتی انیمیشنی در جریان است کار می‌کند (Event). ctypes هنگام فراخوانیِ DwmFlush
    GIL را آزاد می‌کند، پس برنامه‌ی اصلی بلاک نمی‌شود."""

    def __init__(self, clock: "FrameClock", flush):
        super().__init__(name="vida-vsync", daemon=True)
        self._clock = clock
        self._flush = flush
        self.active = threading.Event()
        self.quit = False

    def run(self):
        fast = 0
        last = time.perf_counter()
        try:
            while True:
                self.active.wait()
                if self.quit:
                    return
                result = self._flush()
                now = time.perf_counter()
                # اگر DwmFlush خطا بدهد یا فوراً برگردد (مثلاً دسکتاپ ریموت/بدون نمایشگر) حلقه‌ی
                # شلوغ نمی‌خواهیم؛ بعد از چند بار به QTimer برمی‌گردیم.
                if result != 0 or (now - last) < 0.001:
                    fast += 1
                    if fast >= 3:
                        self._clock._report_failure()
                        return
                    time.sleep(0.004)
                else:
                    fast = 0
                last = now
                self._clock._post_tick()
        except Exception:
            try:
                self._clock._report_failure()
            except Exception:
                pass


# ------------------------------------------------------------------- ساعت
class FrameClock(QObject):
    """ساعتِ مرکزی انیمیشن‌ها؛ یک نمونه برای کل برنامه (باید در ترد اصلی ساخته/استفاده شود)."""

    _vsync = Signal()      # از ترد vsync (صف‌شده) به ترد اصلی
    _failed = Signal()

    _instance: "FrameClock | None" = None

    @classmethod
    def instance(cls) -> "FrameClock":
        if cls._instance is None:
            cls._instance = cls(QCoreApplication.instance())
        return cls._instance

    def __init__(self, parent: QObject | None = None, flush_factory=_dwm_flush_factory):
        super().__init__(parent)
        self._animations: list = []
        self._ticking = False
        self._pending = False
        self._thread: _VsyncThread | None = None
        self._flush_factory = flush_factory
        self._thread_ok = True

        self._timer = QTimer(self)
        self._timer.setTimerType(Qt.PreciseTimer)
        self._timer.timeout.connect(self._tick)

        self._vsync.connect(self._on_vsync, Qt.QueuedConnection)
        self._failed.connect(self._on_failed, Qt.QueuedConnection)
        app = QCoreApplication.instance()
        if app is not None:
            app.aboutToQuit.connect(self.shutdown)

    # --- اطلاعات (برای دیباگ) ---
    @property
    def source(self) -> str:
        return "vsync-thread" if self._use_thread() else f"timer@{self.refresh_rate():.0f}Hz"

    @staticmethod
    def refresh_rate() -> float:
        """رفرش ریتِ مانیتوری که پنجره‌ی فعال روی آن است (پیش‌فرض ۶۰)."""
        try:
            window = QGuiApplication.focusWindow()
            screen = window.screen() if window is not None else QGuiApplication.primaryScreen()
            hz = float(screen.refreshRate()) if screen is not None else 60.0
        except Exception:
            hz = 60.0
        return hz if 24.0 <= hz <= 1000.0 else 60.0

    # --- ثبت انیمیشن‌ها ---
    def add(self, animation) -> None:
        if animation not in self._animations:
            self._animations.append(animation)
        self._start()

    def remove(self, animation) -> None:
        try:
            self._animations.remove(animation)
        except ValueError:
            pass
        if not self._animations:
            self._halt()

    # --- روشن/خاموش‌کردن ---
    def _use_thread(self) -> bool:
        return self._thread_ok and self._flush_factory is not None and self._flush_factory() is not None

    def _start(self) -> None:
        if self._ticking:
            return
        self._ticking = True
        if self._thread_ok and self._thread is None and self._flush_factory is not None:
            flush = self._flush_factory()
            if flush is not None:
                self._thread = _VsyncThread(self, flush)
                self._thread.start()
            else:
                self._thread_ok = False
        if self._thread_ok and self._thread is not None:
            self._thread.active.set()
        else:
            self._timer.start(max(1, round(1000.0 / self.refresh_rate())))

    def _halt(self) -> None:
        self._ticking = False
        self._timer.stop()
        if self._thread is not None:
            self._thread.active.clear()

    def shutdown(self) -> None:
        self._halt()
        self._animations.clear()
        if self._thread is not None:
            self._thread.quit = True
            self._thread.active.set()
            self._thread = None

    # --- از ترد vsync ---
    def _post_tick(self) -> None:
        if self._pending:        # ترد اصلی هنوز فریمِ قبلی را تمام نکرده: فریم‌ها روی هم تلنبار نشوند
            return
        self._pending = True
        try:
            self._vsync.emit()
        except RuntimeError:     # در حال خروج از برنامه
            self._pending = False

    def _report_failure(self) -> None:
        try:
            self._failed.emit()
        except RuntimeError:
            pass

    def _on_failed(self) -> None:
        self._thread_ok = False
        if self._thread is not None:
            self._thread.quit = True
            self._thread.active.set()
            self._thread = None
        if self._ticking:
            self._timer.start(max(1, round(1000.0 / self.refresh_rate())))

    # --- ترد اصلی ---
    def _on_vsync(self) -> None:
        self._pending = False
        if self._ticking:
            self._tick()

    def _tick(self) -> None:
        now = time.perf_counter()
        for animation in list(self._animations):
            try:
                animation._advance(now)
            except RuntimeError:  # آبجکت C++ ِ انیمیشن/هدف حذف شده
                self.remove(animation)


# --------------------------------------------------------------- درون‌یابی
def _lerp(a, b, t: float):
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        value = a + (b - a) * t
        return round(value) if isinstance(a, int) and isinstance(b, int) else float(value)
    if isinstance(a, QPoint):
        return QPoint(round(a.x() + (b.x() - a.x()) * t), round(a.y() + (b.y() - a.y()) * t))
    if isinstance(a, QPointF):
        return QPointF(a.x() + (b.x() - a.x()) * t, a.y() + (b.y() - a.y()) * t)
    if isinstance(a, QRect):
        return QRect(round(a.x() + (b.x() - a.x()) * t), round(a.y() + (b.y() - a.y()) * t),
                     round(a.width() + (b.width() - a.width()) * t),
                     round(a.height() + (b.height() - a.height()) * t))
    if isinstance(a, QRectF):
        return QRectF(a.x() + (b.x() - a.x()) * t, a.y() + (b.y() - a.y()) * t,
                      a.width() + (b.width() - a.width()) * t, a.height() + (b.height() - a.height()) * t)
    if isinstance(a, QColor):
        return QColor(round(a.red() + (b.red() - a.red()) * t), round(a.green() + (b.green() - a.green()) * t),
                      round(a.blue() + (b.blue() - a.blue()) * t), round(a.alpha() + (b.alpha() - a.alpha()) * t))
    return b if t >= 1.0 else a


# ------------------------------------------------------------- انیمیشن‌ها
class VariantAnimation(QObject):
    """جایگزین QVariantAnimation که با FrameClock (هم‌گام با رفرش ریت) تغذیه می‌شود."""

    valueChanged = Signal(object)
    finished = Signal()

    Stopped, Paused, Running = 0, 1, 2
    KeepWhenStopped, DeleteWhenStopped = 0, 1

    def __init__(self, parent: QObject | None = None):
        super().__init__(parent)
        self._start_value = None
        self._end_value = None
        self._duration = 250
        self._delay = 0
        self._loops = 1
        self._easing = QEasingCurve(QEasingCurve.Linear)
        self._state = VariantAnimation.Stopped
        self._t0: float | None = None
        self._paused_at = 0.0
        self._delete_when_stopped = False
        self._value = None

    # --- تنظیمات ---
    def setStartValue(self, value) -> None:
        self._start_value = value

    def setEndValue(self, value) -> None:
        self._end_value = value

    def setDuration(self, msecs: int) -> None:
        self._duration = int(msecs)

    def duration(self) -> int:
        return self._duration

    def setDelay(self, msecs: int) -> None:
        """تأخیرِ پیش از شروعِ واقعی (جایگزین QPauseAnimation)."""
        self._delay = max(0, int(msecs))

    def setEasingCurve(self, easing) -> None:
        self._easing = QEasingCurve(easing)

    def setLoopCount(self, count: int) -> None:
        self._loops = int(count)   # ‎-1 = بی‌نهایت

    def state(self) -> int:
        return self._state

    def currentValue(self):
        return self._value

    # --- کنترل ---
    def start(self, policy: int = 0) -> None:
        clock = FrameClock.instance()
        self._delete_when_stopped = int(policy) == VariantAnimation.DeleteWhenStopped
        self._t0 = None
        self._value = None
        self._prepare()
        self._state = VariantAnimation.Running
        clock.add(self)

    def stop(self) -> None:
        if self._state == VariantAnimation.Stopped:
            return
        self._state = VariantAnimation.Stopped
        FrameClock.instance().remove(self)
        if self._delete_when_stopped:
            self.deleteLater()

    def pause(self) -> None:
        if self._state != VariantAnimation.Running:
            return
        self._state = VariantAnimation.Paused
        self._paused_at = time.perf_counter()
        FrameClock.instance().remove(self)

    def resume(self) -> None:
        if self._state != VariantAnimation.Paused:
            return
        if self._t0 is not None:
            self._t0 += time.perf_counter() - self._paused_at
        self._state = VariantAnimation.Running
        FrameClock.instance().add(self)

    # --- داخلی ---
    def _prepare(self) -> None:
        """نقطه‌ی توسعه: PropertyAnimation اینجا مقدارِ شروع را از ویژگیِ فعلی می‌خواند."""

    def _apply(self, value) -> None:
        if self._value is not None and value == self._value:
            return  # مقدارِ تکراری (مثلاً int گردشده) → بازنقاشیِ بی‌دلیل نکن
        self._value = value
        self._on_value(value)
        self.valueChanged.emit(value)

    def _on_value(self, value) -> None:
        pass

    def _advance(self, now: float) -> None:
        if self._state != VariantAnimation.Running:
            return
        if self._t0 is None:
            # اولین تیک = لحظه‌ی صفر؛ اگر ترد اصلی قبل از آن درگیر بوده، انیمیشن «پرش» نمی‌کند
            self._t0 = now + self._delay / 1000.0
        elapsed = (now - self._t0) * 1000.0
        if elapsed < 0:
            return  # هنوز در تأخیر

        duration = self._duration
        total = float("inf") if self._loops < 0 else duration * max(self._loops, 1)
        done = duration <= 0 or elapsed >= total
        start, end = self._start_value, self._end_value
        if start is None or end is None:
            value = end if end is not None else start
        elif done:
            value = end
        else:
            progress = (elapsed % duration) / duration
            value = _lerp(start, end, self._easing.valueForProgress(progress))
        if value is not None:
            self._apply(value)
        if done:
            self._state = VariantAnimation.Stopped
            FrameClock.instance().remove(self)
            self.finished.emit()
            if self._delete_when_stopped:
                self.deleteLater()


class PropertyAnimation(VariantAnimation):
    """جایگزین QPropertyAnimation: ویژگیِ Qt ِ یک آبجکت را (با نامِ bytes/str) انیمیت می‌کند."""

    def __init__(self, target: QObject, property_name, parent: QObject | None = None):
        super().__init__(parent)
        self._target = target
        self._name = property_name.decode() if isinstance(property_name, (bytes, bytearray)) else str(property_name)

    def _prepare(self) -> None:
        if self._start_value is None:
            self._start_value = self._target.property(self._name)

    def _on_value(self, value) -> None:
        if isinstance(value, float):
            current = self._target.property(self._name)
            if isinstance(current, int) and not isinstance(current, bool):
                value = round(value)   # ویژگی‌ی عددیِ صحیح (value / maximumHeight ...)
        self._target.setProperty(self._name, value)

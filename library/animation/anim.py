"""ابزارهای مشترک انیمیشن و جلوه‌های بومی (Native) ویدا.

همه‌ی انیمیشن‌ها از اینجا می‌آیند تا رفتار یکسان باشد و اگر کاربر در ویندوز
«Animation effects» را خاموش کرده باشد، همه‌چیز بدون انیمیشن و فوری اعمال شود.
"""

from __future__ import annotations

import sys
import time

from PySide6.QtCore import (
    QEasingCurve, QEvent, QObject, QPoint, QPointF, QRectF, QSize, QTimer, Qt, Signal,
)
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (
    QFrame, QGraphicsOpacityEffect, QPushButton, QStackedWidget, QWidget,
)

from library.animation.engine import FrameClock, PropertyAnimation, VariantAnimation

QWIDGETSIZE_MAX = 16777215

# ---------- تنظیم سیستم ----------
_anim_cache = (0.0, True)


def animations_enabled() -> bool:
    """در ویندوز، تنظیم «Show animations in Windows» را رعایت می‌کند (نتیجه ۱ ثانیه کش می‌شود)."""
    global _anim_cache
    if sys.platform != "win32":
        return True
    now = time.monotonic()
    if now - _anim_cache[0] < 1.0:
        return _anim_cache[1]
    value = True
    try:
        import ctypes
        flag = ctypes.c_int(1)
        if ctypes.windll.user32.SystemParametersInfoW(0x1042, 0, ctypes.byref(flag), 0):  # SPI_GETCLIENTAREAANIMATION
            value = bool(flag.value)
    except Exception:
        value = True
    _anim_cache = (now, value)
    return value


def lerp_color(a: QColor, b: QColor, t: float) -> QColor:
    t = max(0.0, min(1.0, t))
    return QColor(
        round(a.red() + (b.red() - a.red()) * t),
        round(a.green() + (b.green() - a.green()) * t),
        round(a.blue() + (b.blue() - a.blue()) * t),
        round(a.alpha() + (b.alpha() - a.alpha()) * t),
    )


def enable_native_window_animations(widget: QWidget):
    """ویندوز: پنجره‌ی بدون‌فریم را «Minimize-able» می‌کند تا انیمیشن بومیِ minimize/restore
    و کلیک روی آیکون تسک‌بار برای minimize کار کند. روی سیستم‌های دیگر کاری نمی‌کند."""
    if sys.platform != "win32":
        return
    try:
        import ctypes
        from ctypes import wintypes

        user32 = ctypes.windll.user32
        long_ptr = ctypes.c_ssize_t
        try:
            get_style, set_style = user32.GetWindowLongPtrW, user32.SetWindowLongPtrW
        except AttributeError:  # ویندوز ۳۲بیتی
            get_style, set_style = user32.GetWindowLongW, user32.SetWindowLongW
        get_style.argtypes = [wintypes.HWND, ctypes.c_int]
        get_style.restype = long_ptr
        set_style.argtypes = [wintypes.HWND, ctypes.c_int, long_ptr]
        set_style.restype = long_ptr

        hwnd = int(widget.winId())
        GWL_STYLE, WS_MINIMIZEBOX, WS_SYSMENU = -16, 0x00020000, 0x00080000
        set_style(hwnd, GWL_STYLE, get_style(hwnd, GWL_STYLE) | WS_MINIMIZEBOX | WS_SYSMENU)
        # SWP_NOMOVE | SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE | SWP_FRAMECHANGED
        user32.SetWindowPos(hwnd, 0, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0004 | 0x0010 | 0x0020)
    except Exception:
        pass


# ---------- مقدار عددیِ نرم ----------
class Smooth(QObject):
    """یک مقدار عددی که نرم به هدف می‌رسد (برای هاور، فشردن، انتخاب و ...)."""

    changed = Signal(float)

    def __init__(self, parent: QObject, duration: int = 150, value: float = 0.0,
                 easing: QEasingCurve.Type = QEasingCurve.OutCubic):
        super().__init__(parent)
        self.duration = duration
        self._value = float(value)
        self._anim = VariantAnimation(self)
        self._anim.setEasingCurve(easing)
        self._anim.valueChanged.connect(self._on_value)

    @property
    def value(self) -> float:
        return self._value

    def _on_value(self, v):
        self._value = float(v)
        self.changed.emit(self._value)

    def snap(self, target: float):
        self._anim.stop()
        self._value = float(target)
        self.changed.emit(self._value)

    def to(self, target: float, duration: int | None = None):
        target = float(target)
        self._anim.stop()
        d = self.duration if duration is None else duration
        if d <= 0 or not animations_enabled() or abs(target - self._value) < 1e-4:
            self.snap(target)
            return
        self._anim.setDuration(d)
        self._anim.setStartValue(self._value)
        self._anim.setEndValue(target)
        self._anim.start()


# ---------- fade / slide ----------
def _drop_effect(widget: QWidget, effect: QGraphicsOpacityEffect):
    """افکت را با یک تأخیر کوتاه برمی‌دارد (حذف در میان emit سیگنال امن نیست)."""
    def go():
        try:
            state = getattr(widget, "_fx_state", None)
            if state is not None and state["effect"] is effect:
                widget._fx_state = None
                widget.setGraphicsEffect(None)
        except RuntimeError:
            pass  # ویجت قبلاً حذف شده
    QTimer.singleShot(0, go)


def cancel_fade(widget: QWidget):
    state = getattr(widget, "_fx_state", None)
    if state is None:
        return
    widget._fx_state = None
    try:
        state["group"].stop()
        widget.setGraphicsEffect(None)
    except RuntimeError:
        pass


def fade_in(widget: QWidget, duration: int = 240, delay: int = 0):
    """ظاهرشدن نرم (Opacity). افکت بعد از پایان برداشته می‌شود تا رندر متن خراب نشود."""
    cancel_fade(widget)
    if not animations_enabled() or duration <= 0:
        return
    effect = QGraphicsOpacityEffect(widget)
    effect.setOpacity(0.0)
    widget.setGraphicsEffect(effect)

    anim = PropertyAnimation(effect, b"opacity", effect)
    anim.setDuration(duration)
    anim.setStartValue(0.0)
    anim.setEndValue(1.0)
    anim.setEasingCurve(QEasingCurve.OutCubic)
    anim.setDelay(delay)

    widget._fx_state = {"effect": effect, "group": anim}
    anim.finished.connect(lambda: _drop_effect(widget, effect))
    anim.start()


def slide_fade_in(widget: QWidget, dy: int = 16, duration: int = 460, delay: int = 0):
    """ظاهرشدن نرم همراه با کمی حرکت از پایین (ویجت باید در لی‌اوت جا افتاده باشد)."""
    if not animations_enabled() or duration <= 0:
        return
    fade_in(widget, duration, delay)
    end = widget.pos()
    start = QPoint(end.x(), end.y() + dy)
    widget.move(start)

    anim = PropertyAnimation(widget, b"pos", widget)
    anim.setDuration(duration)
    anim.setStartValue(start)
    anim.setEndValue(end)
    anim.setEasingCurve(QEasingCurve.OutCubic)
    anim.setDelay(delay)
    anim.finished.connect(lambda: widget.move(end))
    anim.start(PropertyAnimation.DeleteWhenStopped)


def set_visible_animated(widget: QWidget, visible: bool, duration: int = 220):
    """باز/بسته‌شدن نرم (ارتفاع + محو) به‌جای پرش ناگهانی. اگر والد دیده نشود، فوری عمل می‌کند."""
    current = getattr(widget, "_lv", None)
    if current is None:
        current = not widget.isHidden()
    if current == visible and getattr(widget, "_collapse", None) is not None:
        return  # انیمیشن همین جهت در جریان است
    widget._lv = visible

    old = getattr(widget, "_collapse", None)
    if old is not None:
        old.stop()
        widget._collapse = None

    parent = widget.parentWidget()
    if (current == visible or not animations_enabled() or parent is None
            or not parent.isVisible() or duration <= 0):
        widget.setMaximumHeight(QWIDGETSIZE_MAX)
        widget.setVisible(visible)
        return

    anim = PropertyAnimation(widget, b"maximumHeight", widget)
    anim.setDuration(duration)
    anim.setEasingCurve(QEasingCurve.OutCubic)

    if visible:
        widget.setMaximumHeight(QWIDGETSIZE_MAX)
        widget.show()
        layout = parent.layout()
        if layout is not None:
            layout.activate()
        target = widget.height()
        if target <= 1:
            target = widget.sizeHint().height()
        widget.setMaximumHeight(0)
        anim.setStartValue(0)
        anim.setEndValue(max(target, 1))
        fade_in(widget, duration)
    else:
        anim.setStartValue(max(widget.height(), 1))
        anim.setEndValue(0)

    def done():
        widget._collapse = None
        widget.setMaximumHeight(QWIDGETSIZE_MAX)
        if not widget._lv:
            widget.hide()

    anim.finished.connect(done)
    widget._collapse = anim
    anim.start(PropertyAnimation.DeleteWhenStopped)


# ---------- انتقال بین صفحه‌ها ----------
class _Snapshot(QWidget):
    RISE = 10  # پیکسل حرکت رو به بالای صفحه‌ی قبلی هنگام محو شدن

    def __init__(self, pixmap: QPixmap, parent: QWidget):
        super().__init__(parent)
        self._pixmap = pixmap
        self._t = 0.0
        self.setAttribute(Qt.WA_TransparentForMouseEvents)

    def set_progress(self, t: float):
        self._t = t
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setOpacity(max(0.0, 1.0 - self._t))
        painter.drawPixmap(QPointF(0, -self.RISE * self._t), self._pixmap)


class AnimatedStack(QStackedWidget):
    """QStackedWidget با انتقال نرم: صفحه‌ی قبلی (به‌صورت عکس) محو می‌شود و صفحه‌ی جدید ظاهر می‌شود."""

    DURATION = 240

    def __init__(self, parent=None):
        super().__init__(parent)
        self._anim: VariantAnimation | None = None
        self._overlay: _Snapshot | None = None
        self._target: QWidget | None = None
        self._effect: QGraphicsOpacityEffect | None = None

    def setCurrentIndex(self, index: int):
        self._transition(self.widget(index), lambda: QStackedWidget.setCurrentIndex(self, index))

    def setCurrentWidget(self, widget: QWidget):
        self._transition(widget, lambda: QStackedWidget.setCurrentWidget(self, widget))

    def _transition(self, target: QWidget | None, apply):
        self._finish()
        old = self.currentWidget()
        if (old is None or target is None or target is old or not self.isVisible()
                or self.width() < 2 or self.height() < 2 or not animations_enabled()):
            apply()
            return

        snapshot = old.grab()
        apply()

        self._overlay = _Snapshot(snapshot, self)
        self._overlay.setGeometry(self.rect())
        self._overlay.show()
        self._overlay.raise_()

        effect = QGraphicsOpacityEffect(target)
        effect.setOpacity(0.0)
        target.setGraphicsEffect(effect)
        self._target, self._effect = target, effect

        anim = VariantAnimation(self)
        anim.setStartValue(0.0)
        anim.setEndValue(1.0)
        anim.setDuration(self.DURATION)
        anim.setEasingCurve(QEasingCurve.OutCubic)
        anim.valueChanged.connect(self._tick)
        anim.finished.connect(self._finish)
        self._anim = anim
        anim.start()

    def _tick(self, value):
        t = float(value)
        if self._overlay is not None:
            self._overlay.set_progress(t)
        if self._effect is not None:
            self._effect.setOpacity(t)

    def _finish(self):
        anim, self._anim = self._anim, None
        if anim is None:
            return
        anim.stop()
        anim.deleteLater()
        if self._overlay is not None:
            self._overlay.hide()
            self._overlay.deleteLater()
            self._overlay = None
        if self._target is not None:
            try:
                self._target.setGraphicsEffect(None)
            except RuntimeError:
                pass
        self._target = self._effect = None

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self._overlay is not None:
            self._overlay.setGeometry(self.rect())


# ---------- دکمه‌ها ----------
class FxButton(QPushButton):
    """دکمه‌ی QSS-دار که با هاور و کلیک، یک لایه‌ی رنگیِ نرم روی خودش می‌کشد (شکل قرصی)."""

    def __init__(self, text: str = "", parent=None):
        super().__init__(text, parent)
        self._hover_color = QColor(255, 255, 255, 13)
        self._press_color = QColor(0, 0, 0, 36)
        self._hover_border: QColor | None = None
        self._hover = Smooth(self, 150)
        self._press = Smooth(self, 90)
        self._hover.changed.connect(lambda _v: self.update())
        self._press.changed.connect(lambda _v: self.update())

    def set_fx(self, hover: QColor, press: QColor, hover_border: QColor | None = None):
        self._hover_color, self._press_color, self._hover_border = hover, press, hover_border

    def enterEvent(self, event):
        self._hover.to(1)
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hover.to(0)
        self._press.to(0)
        super().leaveEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._press.to(1)
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        self._press.to(0)
        super().mouseReleaseEvent(event)

    def paintEvent(self, event):
        super().paintEvent(event)
        h, p = self._hover.value, self._press.value
        if (h < 0.01 and p < 0.01) or not self.isEnabled():
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        radius = rect.height() / 2
        shape = QPainterPath()
        shape.addRoundedRect(rect, radius, radius)
        if h >= 0.01:
            color = QColor(self._hover_color)
            color.setAlphaF(color.alphaF() * h)
            painter.fillPath(shape, color)
            if self._hover_border is not None:
                border = QColor(self._hover_border)
                border.setAlphaF(border.alphaF() * h)
                painter.setPen(QPen(border, 1))
                painter.drawPath(shape)
        if p >= 0.01:
            color = QColor(self._press_color)
            color.setAlphaF(color.alphaF() * p)
            painter.fillPath(shape, color)


class ScaleIconButton(QPushButton):
    """دکمه‌ی آیکونی: در هاور کمی بزرگ می‌شود، هنگام کلیک جمع می‌شود و (اختیاری) بین دو آیکون محو می‌شود."""

    def __init__(self, icon_path: str, hover_icon_path: str | None = None, icon_size: QSize | None = None,
                 hover_scale: float = 1.05, press_scale: float = 0.94, parent=None):
        super().__init__(parent)
        self._icon = QIcon(icon_path)
        self._hover_icon = QIcon(hover_icon_path) if hover_icon_path else None
        self._hover_scale, self._press_scale = hover_scale, press_scale
        self._hover = Smooth(self, 160)
        self._press = Smooth(self, 90)
        self._hover.changed.connect(lambda _v: self.update())
        self._press.changed.connect(lambda _v: self.update())

        self.setCursor(Qt.PointingHandCursor)
        self.setFlat(True)
        self.setIcon(self._icon)  # برای sizeHint درست
        if icon_size is not None:
            self.setIconSize(icon_size)

    def enterEvent(self, event):
        self._hover.to(1)
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hover.to(0)
        self._press.to(0)
        super().leaveEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._press.to(1)
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        self._press.to(0)
        super().mouseReleaseEvent(event)

    def paintEvent(self, event):
        size = self.iconSize()
        if size.isEmpty():
            size = self.size()
        dpr = self.devicePixelRatioF()
        h, p = self._hover.value, self._press.value
        scale = 1 + (self._hover_scale - 1) * h - (1 - self._press_scale) * p

        painter = QPainter(self)
        painter.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        painter.translate(self.rect().center().x() + 0.5, self.rect().center().y() + 0.5)
        painter.scale(scale, scale)
        target = QRectF(-size.width() / 2, -size.height() / 2, size.width(), size.height())

        base = self._icon.pixmap(size, dpr)
        if self._hover_icon is None:
            painter.drawPixmap(target, base, QRectF(base.rect()))
        else:
            hover = self._hover_icon.pixmap(size, dpr)
            painter.setOpacity(1 - h)
            painter.drawPixmap(target, base, QRectF(base.rect()))
            painter.setOpacity(h)
            painter.drawPixmap(target, hover, QRectF(hover.rect()))


# ---------- حاشیه‌ی درخشان ورودی ----------
class GlowFrame(QFrame):
    """فریم گوشه‌گرد که با هاور و فوکوس، حاشیه و زمینه‌اش نرم روشن می‌شود."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._radius = 26
        self._hover = Smooth(self, 180)
        self._focus = Smooth(self, 220)
        self._hover.changed.connect(lambda _v: self.update())
        self._focus.changed.connect(lambda _v: self.update())

    def set_radius(self, radius: int):
        self._radius = radius
        self.update()

    def watch_focus(self, widget: QWidget):
        widget.installEventFilter(self)

    def eventFilter(self, obj, event):
        if event.type() == QEvent.FocusIn:
            self._focus.to(1)
        elif event.type() == QEvent.FocusOut:
            self._focus.to(0)
        return False

    def enterEvent(self, event):
        self._hover.to(1)
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hover.to(0)
        super().leaveEvent(event)

    def paintEvent(self, event):
        super().paintEvent(event)
        level = max(self._focus.value, 0.45 * self._hover.value)
        if level < 0.01:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        shape = QPainterPath()
        shape.addRoundedRect(rect, self._radius, self._radius)
        painter.fillPath(shape, QColor(255, 255, 255, round(10 * level)))
        painter.setPen(QPen(QColor(255, 255, 255, round(105 * level)), 1))
        painter.drawPath(shape)


# ---------- نشانگر لغزنده (Segmented / Chip) ----------
class SlidingPill(QWidget):
    def __init__(self, parent: QWidget, radius: int):
        super().__init__(parent)
        self._radius = radius
        self._color = QColor("#f2f2f2")
        self.setAttribute(Qt.WA_TransparentForMouseEvents)

    def set_color(self, color: QColor):
        self._color = color
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        path = QPainterPath()
        path.addRoundedRect(QRectF(self.rect()), self._radius, self._radius)
        painter.fillPath(path, self._color)


class PillController(QObject):
    """نشانگر سفیدِ پشتِ دکمه‌ی انتخاب‌شده که با لغزش به دکمه‌ی جدید می‌رود."""

    ENABLED = QColor("#f2f2f2")
    DISABLED = QColor("#2a2a2a")

    def __init__(self, host: QWidget, radius: int):
        super().__init__(host)
        self._host = host
        self.pill = SlidingPill(host, radius)
        self.pill.hide()
        self._anim = PropertyAnimation(self.pill, b"geometry", self)
        self._anim.setDuration(280)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)

    def refresh_color(self):
        self.pill.set_color(self.ENABLED if self._host.isEnabled() else self.DISABLED)

    def place(self, button: QWidget | None, animate: bool):
        if button is None:
            self.pill.hide()
            return
        rect = button.geometry()
        if rect.width() <= 0 or rect.height() <= 0:
            return
        self.refresh_color()
        self._anim.stop()
        if animate and self.pill.isVisible() and animations_enabled():
            self._anim.setStartValue(self.pill.geometry())
            self._anim.setEndValue(rect)
            self._anim.start()
        else:
            self.pill.setGeometry(rect)
            self.pill.show()
            self.pill.lower()


def logically_visible(widget: QWidget) -> bool:
    """وضعیت نمایشِ مورد نظر (نه لزوماً وضعیت لحظه‌ای وسط یک انیمیشن)."""
    lv = getattr(widget, "_lv", None)
    return (not widget.isHidden()) if lv is None else lv


def set_on_state(buttons, checked) -> None:
    """خاصیت QSS «on» را فقط روی دکمه‌ی انتخاب‌شده می‌گذارد (رنگ متن روی نشانگر سفید)."""
    checked_key = checked.property("key") if checked is not None else None
    for button in buttons:
        on = checked_key is not None and button.property("key") == checked_key
        if bool(button.property("on")) != on:
            button.setProperty("on", on)
            button.style().unpolish(button)
            button.style().polish(button)

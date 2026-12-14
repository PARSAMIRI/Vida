"""صفحه‌ی دانلود: پیش‌نمایش (ویدیو یا عکس)، گزینه‌ها و پیشرفت دانلود.

حالت‌ها: خالی ← در حال دریافت ← آماده ← در حال دانلود، و خطا.
برای ویدیو: نوع دانلود (تصویر+صدا، فقط صدا، بدون صدا، کاور) و کیفیت.
برای عکس: فرمت ذخیره (اصلی، JPG، PNG، WEBP).
برای پست‌های چندتایی (carousel / آلبوم): نوار بندانگشتی با انتخاب هر مورد."""

import shutil
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlparse

from PySide6.QtCore import (
    QEasingCurve, QEvent, QPointF, QRect, QRectF, QSize, Qt, QTimer, QUrl, Signal,
)
from PySide6.QtGui import (
    QColor, QDesktopServices, QFont, QFontMetrics, QLinearGradient, QPainter,
    QPainterPath, QPen, QPixmap,
)
from PySide6.QtWidgets import (
    QButtonGroup, QFileDialog, QFrame, QGridLayout, QHBoxLayout, QLabel,
    QProgressBar, QPushButton, QScrollArea, QSizePolicy, QStackedWidget,
    QVBoxLayout, QWidget,
)

from library.animation.anim import (
    AnimatedStack, FxButton, PillController, Smooth, animations_enabled, fade_in, lerp_color,
    logically_visible, set_on_state, set_visible_animated,
)
from library.animation.engine import PropertyAnimation, VariantAnimation
from library.paths.paths import abs_path
from library.worker.worker import DownloadWorker, InfoWorker, default_download_dir

GOOD = "#5be584"
BAD = "#ff7a7a"

STYLE = """
QWidget { font-size: 13px; }
QLabel { color: #e9e9e9; background: transparent; }

#card {
    background: rgba(16, 16, 16, 0.66);
    border: 1px solid #262626;
    border-radius: 20px;
}
#sectionLabel { color: #8c8c8c; font-size: 12px; }
#titleLabel   { color: #f6f6f6; font-size: 17px; font-weight: 600; }
#metaLabel    { color: #9a9a9a; font-size: 12px; }
#noteLabel    { color: #8c8c8c; font-size: 12px; }
#statusLabel  { color: #bdbdbd; font-size: 12px; }
#percentLabel { color: #f2f2f2; font-size: 12px; font-weight: 600; }
#pathLabel    { color: #bdbdbd; font-size: 12px; }
#hugeTitle    { color: #f2f2f2; font-size: 17px; font-weight: 600; }
#dimText      { color: #8c8c8c; font-size: 13px; }
#errorText    { color: #b9b9b9; font-size: 12px; }
#errorGlyph {
    color: #ff7a7a; font-size: 24px; font-weight: 700;
    border: 1px solid #4a2a2a; border-radius: 26px; background: rgba(255, 122, 122, 0.07);
}
#warnLabel {
    color: #e8c46a; font-size: 12px; padding: 8px 10px;
    background: rgba(232, 196, 106, 0.07);
    border: 1px solid rgba(232, 196, 106, 0.22); border-radius: 12px;
}
#platformChip {
    background: rgba(255, 255, 255, 0.045); border: 1px solid #262626; border-radius: 15px;
}
#platformChip QLabel { color: #cfcfcf; font-size: 12px; }

#segTrack {
    background: rgba(255, 255, 255, 0.045); border: 1px solid #232323; border-radius: 18px;
}
QPushButton#seg {
    background: transparent; color: #a8a8a8; border: none; border-radius: 14px;
    padding: 6px 4px; font-size: 13px;
}
QPushButton#seg:hover { color: #ffffff; }
QPushButton#seg:disabled { color: #4d4d4d; }
/* پس‌زمینه‌ی سفید را نشانگر لغزنده می‌کشد؛ اینجا فقط رنگ متنِ مورد انتخاب‌شده عوض می‌شود */
QPushButton#seg[on="true"] { color: #0a0a0a; font-weight: 600; }
QPushButton#seg[on="true"]:disabled { color: #7a7a7a; }

QPushButton#chip {
    background: transparent; color: #b8b8b8; border: 1px solid #2a2a2a;
    border-radius: 15px; padding: 4px 6px; font-size: 12px;
}
QPushButton#chip:hover { border-color: #4a4a4a; color: #ffffff; }
QPushButton#chip:disabled { color: #4d4d4d; border-color: #1f1f1f; }
QPushButton#chip[on="true"] { color: #0a0a0a; border-color: transparent; font-weight: 600; }
QPushButton#chip[on="true"]:disabled { color: #7a7a7a; border-color: transparent; }

QPushButton#primary {
    background: #f4f4f4; color: #0a0a0a; border: none; border-radius: 23px;
    font-size: 14px; font-weight: 700; min-height: 46px;
}
QPushButton#primary:disabled { background: #1b1b1b; color: #5a5a5a; }

QPushButton#primarySmall {
    background: #f4f4f4; color: #0a0a0a; border: none; border-radius: 18px;
    font-weight: 700; min-height: 36px; padding: 0 22px;
}

QPushButton#ghost, QPushButton#ghostWide, QPushButton#ghostSmall {
    background: transparent; color: #cfcfcf; border: 1px solid #2a2a2a;
}
QPushButton#ghost       { border-radius: 16px; padding: 7px 18px; }
QPushButton#ghostWide   { border-radius: 23px; min-height: 44px; font-size: 14px; }
QPushButton#ghostSmall  { border-radius: 13px; padding: 4px 12px; font-size: 12px; }
QPushButton#ghost:hover, QPushButton#ghostWide:hover, QPushButton#ghostSmall:hover {
    color: #ffffff;  /* پس‌زمینه و حاشیه‌ی هاور را FxButton نرم می‌کشد */
}
QPushButton#ghost:disabled, QPushButton#ghostSmall:disabled { color: #4d4d4d; border-color: #1f1f1f; }

QPushButton#link {
    background: transparent; border: none; color: #9a9a9a; font-size: 12px; padding: 2px 6px;
}
QPushButton#link:hover { color: #ffffff; }
QPushButton#link:disabled { color: #4d4d4d; }

QProgressBar {
    background: #1b1b1b; border: none; border-radius: 3px;
    min-height: 6px; max-height: 6px;
}
QProgressBar::chunk { background: #f2f2f2; border-radius: 3px; }
"""


# ---------- پلتفرم‌ها (آیکون‌ها از روی sprite همان sup.png بریده می‌شوند) ----------
ICON_SLICES = [  # x, y, w, h داخل sup.png
    (154, 22, 14, 14), (183, 22, 14, 14), (212, 22, 14, 14), (241, 22, 20, 14),
    (276, 22, 14, 14), (305, 22, 14, 14), (334, 22, 14, 14),
]
PLATFORMS = (  # دامنه، نام، شماره‌ی آیکون
    ("facebook.com", "Facebook", 0), ("fb.watch", "Facebook", 0), ("fb.com", "Facebook", 0),
    ("x.com", "X", 1), ("twitter.com", "X", 1),
    ("instagram.com", "Instagram", 2),
    ("youtube.com", "YouTube", 3), ("youtu.be", "YouTube", 3),
    ("reddit.com", "Reddit", 4), ("redd.it", "Reddit", 4),
    ("pinterest.com", "Pinterest", 5), ("pin.it", "Pinterest", 5),
    ("kick.com", "Kick", 6),
)

QUALITY_LADDER = (2160, 1440, 1080, 720, 480, 360, 240)
_FA_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")


# ---------- توابع کمکی ----------
def fa(value) -> str:
    return str(value).translate(_FA_DIGITS)


def fmt_duration(seconds) -> str:
    seconds = int(seconds or 0)
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def fmt_size(num: int) -> str:
    value = float(num)
    for unit in ("B", "KB", "MB", "GB"):
        if value < 1024 or unit == "GB":
            return f"{value:.0f} {unit}" if unit == "B" else f"{value:.1f} {unit}"
        value /= 1024
    return ""


def detect_platform(url: str) -> tuple[str, int | None]:
    host = (urlparse(url if "://" in url else "https://" + url).hostname or "").lower()
    host = host[4:] if host.startswith("www.") else host
    for domain, name, icon in PLATFORMS:
        if host == domain or host.endswith("." + domain):
            return name, icon
    if "pinterest." in host:
        return "Pinterest", 5
    return host or "لینک", None


def is_rtl_text(text: str) -> bool:
    for ch in text:
        if ch.isalpha():
            return "\u0590" <= ch <= "\u08ff" or "\ufb50" <= ch <= "\ufdff" or "\ufe70" <= ch <= "\ufeff"
    return True


def set_auto_text(label: QLabel, text: str):
    """جهت و تراز متن را از روی اولین حرف تعیین می‌کند (عنوان انگلیسی چپ‌چین، فارسی راست‌چین)."""
    label.setLayoutDirection(Qt.RightToLeft if is_rtl_text(text) else Qt.LeftToRight)
    label.setAlignment(Qt.AlignLeading | Qt.AlignTop)
    label.setText(text)


# جلوه‌ی هاور/کلیک نرم برای دکمه‌های اصلی: (رنگ هاور، رنگ کلیک، حاشیه‌ی هاور)
_BUTTON_FX = {
    "primary": (QColor(255, 255, 255, 150), QColor(0, 0, 0, 36), None),
    "primarySmall": (QColor(255, 255, 255, 150), QColor(0, 0, 0, 36), None),
    "ghost": (QColor(255, 255, 255, 13), QColor(255, 255, 255, 20), QColor("#3c3c3c")),
    "ghostWide": (QColor(255, 255, 255, 13), QColor(255, 255, 255, 20), QColor("#3c3c3c")),
    "ghostSmall": (QColor(255, 255, 255, 13), QColor(255, 255, 255, 20), QColor("#3c3c3c")),
}


def make_button(text: str, name: str, parent=None) -> QPushButton:
    if name in _BUTTON_FX:
        button = FxButton(text, parent)
        button.set_fx(*_BUTTON_FX[name])
    else:
        button = QPushButton(text, parent)
    button.setObjectName(name)
    button.setCursor(Qt.PointingHandCursor)
    button.setFocusPolicy(Qt.NoFocus)
    if name == "ghostSmall":
        button.setFixedHeight(26)
    return button


class ElidedLabel(QLabel):
    """برچسب تک‌خطی که متن بلند را وسط‌چین با «…» کوتاه می‌کند."""

    def __init__(self, mode=Qt.ElideMiddle, parent=None):
        super().__init__(parent)
        self._full = ""
        self._mode = mode
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.setMinimumWidth(10)

    def set_full_text(self, text: str):
        self._full = text
        self.setToolTip(text)
        self._apply()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._apply()

    def _apply(self):
        QLabel.setText(self, self.fontMetrics().elidedText(self._full, self._mode, max(0, self.width() - 2)))


# ---------- ویجت‌های سفارشی ----------
class _ShimmerBase(QWidget):
    """پایه‌ی ویجت‌های «در حال بارگذاری» که یک نوار نور از روی‌شان رد می‌شود."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._phase = 0.0
        self._shimmering = False
        self._shimmer = VariantAnimation(self)
        self._shimmer.setStartValue(0.0)
        self._shimmer.setEndValue(1.0)
        self._shimmer.setDuration(1500)
        self._shimmer.setLoopCount(-1)
        self._shimmer.valueChanged.connect(self._on_phase)

    def start_shimmer(self):
        self._shimmering = True
        self._shimmer.start()
        self.update()

    def stop_shimmer(self):
        self._shimmering = False
        self._shimmer.stop()
        self.update()

    def hideEvent(self, event):
        if self._shimmering:
            self._shimmer.pause()
        super().hideEvent(event)

    def showEvent(self, event):
        if self._shimmering:
            self._shimmer.resume()
        super().showEvent(event)

    def _on_phase(self, value):
        self._phase = float(value)
        if self._shimmering:
            self.update()

    def paint_shimmer(self, painter: QPainter, shape: QPainterPath, rect: QRectF):
        painter.save()
        painter.setClipPath(shape)
        painter.fillPath(shape, QColor(255, 255, 255, 12))
        band = rect.width() * 0.45
        x = rect.left() + (self._phase * 1.6 - 0.3) * rect.width()
        gradient = QLinearGradient(x, 0, x + band, 0)
        gradient.setColorAt(0.0, QColor(255, 255, 255, 0))
        gradient.setColorAt(0.5, QColor(255, 255, 255, 24))
        gradient.setColorAt(1.0, QColor(255, 255, 255, 0))
        painter.fillRect(rect, gradient)
        painter.restore()


class Skeleton(_ShimmerBase):
    """نوار خاکستری متحرک به‌جای متنی که هنوز نیامده."""

    def __init__(self, height: int = 14, radius: int = 6, parent=None):
        super().__init__(parent)
        self._radius = radius
        self.setFixedHeight(height)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        rect = QRectF(self.rect())
        shape = QPainterPath()
        shape.addRoundedRect(rect, self._radius, self._radius)
        self.paint_shimmer(painter, shape, rect)


class ArrowButton(QPushButton):
    """دکمه‌ی گرد نیمه‌شفاف با فلش، برای مرور موردهای یک پست."""

    def __init__(self, direction: str, parent=None):
        super().__init__(parent)
        self._direction = direction
        self._hover = Smooth(self, 150)
        self._press = Smooth(self, 90)
        self._hover.changed.connect(lambda _v: self.update())
        self._press.changed.connect(lambda _v: self.update())
        self.setFixedSize(34, 34)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.NoFocus)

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
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        c = QPointF(self.rect().center()) + QPointF(0.5, 0.5)
        scale = 1 + 0.08 * self._hover.value - 0.1 * self._press.value
        painter.translate(c)
        painter.scale(scale, scale)
        painter.translate(-c)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(0, 0, 0, round(140 + 60 * self._hover.value)))
        painter.drawEllipse(self.rect().adjusted(1, 1, -1, -1))
        painter.setPen(QPen(QColor("#ffffff"), 2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        c = QPointF(self.rect().center())
        s = -1 if self._direction == "left" else 1
        path = QPainterPath(QPointF(c.x() - s * 3, c.y() - 6))
        path.lineTo(c.x() + s * 3, c.y())
        path.lineTo(c.x() - s * 3, c.y() + 6)
        painter.drawPath(path)


class PreviewWidget(_ShimmerBase):
    """کارت پیش‌نمایش: ویدیو با برش cover، عکس با نمایش کامل (contain).
    نشان نوع، مدت ویدیو، شمارنده‌ی پست چندتایی و فلش‌های مرور روی آن کشیده می‌شوند."""

    RADIUS = 18
    HEIGHT = 225  # با عرض ~400 تقریباً ۱۶:۹؛ تامبنیل ویدیو تقریباً بدون برش دیده می‌شود
    previous_requested = Signal()
    next_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(self.HEIGHT)
        self.setMinimumWidth(320)
        self._pixmap = QPixmap()
        self._contain = False
        self._badge = ""
        self._duration = ""
        self._counter = ""
        self._platform_name = ""
        self._platform_icon = QPixmap()
        self._loading = False
        self._fade = 1.0
        self._scaled: QPixmap | None = None
        self._scaled_key = None

        self._fade_anim = VariantAnimation(self)
        self._fade_anim.setStartValue(0.0)
        self._fade_anim.setEndValue(1.0)
        self._fade_anim.setDuration(300)
        self._fade_anim.setEasingCurve(QEasingCurve.OutCubic)
        self._fade_anim.valueChanged.connect(self._on_fade)

        self._prev = ArrowButton("left", self)
        self._next = ArrowButton("right", self)
        self._prev.clicked.connect(self.previous_requested)
        self._next.clicked.connect(self.next_requested)
        self._prev.hide()
        self._next.hide()

    # --- API ---
    def set_loading(self):
        self._loading = True
        self._pixmap = QPixmap()
        self._badge = self._duration = self._counter = ""
        self._prev.hide()
        self._next.hide()
        self.start_shimmer()

    def set_media(self, pixmap: QPixmap, contain: bool, badge: str, duration: str, counter: str):
        self._loading = False
        self.stop_shimmer()
        self._pixmap = pixmap
        self._contain = contain
        self._badge, self._duration, self._counter = badge, duration, counter
        self._scaled_key = None
        self._fade = 0.0
        self._fade_anim.stop()
        self._fade_anim.start()
        self.update()

    def set_platform(self, name: str, icon_index: int | None, sprite: QPixmap):
        self._platform_name = name or ""
        self._platform_icon = QPixmap()
        if icon_index is not None and not sprite.isNull():
            x, y, w, h = ICON_SLICES[icon_index]
            self._platform_icon = sprite.copy(x, y, w, h)
        self.update()

    def set_navigation(self, show_previous: bool, show_next: bool):
        self._prev.setVisible(show_previous)
        self._next.setVisible(show_next)

    def _on_fade(self, value):
        self._fade = float(value)
        self.update()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        y = (self.height() - self._prev.height()) // 2
        self._prev.move(10, y)
        self._next.move(self.width() - self._next.width() - 10, y)

    # --- رسم ---
    def _display_pixmap(self, size: QSize, contain: bool):
        dpr = self.devicePixelRatioF()
        key = (size.width(), size.height(), contain, dpr, self._pixmap.cacheKey())
        if key != self._scaled_key:
            mode = Qt.KeepAspectRatio if contain else Qt.KeepAspectRatioByExpanding
            self._scaled = self._pixmap.scaled(
                QSize(round(size.width() * dpr), round(size.height() * dpr)), mode, Qt.SmoothTransformation
            )
            self._scaled_key = key
        return self._scaled, dpr

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        shape = QPainterPath()
        shape.addRoundedRect(rect, self.RADIUS, self.RADIUS)
        painter.fillPath(shape, QColor("#0b0b0b"))

        if self._loading:
            self.paint_shimmer(painter, shape, rect)
        elif self._pixmap.isNull():
            painter.setPen(QColor("#5c5c5c"))
            painter.drawText(rect, Qt.AlignCenter, "پیش‌نمایش در دسترس نیست")
        else:
            painter.save()
            painter.setClipPath(shape)
            painter.setOpacity(self._fade)
            self._draw_media(painter, rect)
            painter.restore()
            self._draw_overlays(painter, rect)

        painter.setPen(QPen(QColor("#262626"), 1))
        painter.setBrush(Qt.NoBrush)
        painter.drawPath(shape)

    def _draw_media(self, painter: QPainter, rect: QRectF):
        if self._contain:
            backdrop = QLinearGradient(rect.topLeft(), rect.bottomRight())
            backdrop.setColorAt(0, QColor("#151515"))
            backdrop.setColorAt(1, QColor("#0a0a0a"))
            painter.fillRect(rect, backdrop)
            box = rect.adjusted(14, 14, -14, -14)
            scaled, dpr = self._display_pixmap(box.size().toSize(), True)
            target = QRectF(0, 0, scaled.width() / dpr, scaled.height() / dpr)
            target.moveCenter(box.center())
            clip = QPainterPath()
            clip.addRoundedRect(target, 10, 10)
            painter.setClipPath(clip, Qt.IntersectClip)
            painter.drawPixmap(target, scaled, QRectF(scaled.rect()))
        else:
            scaled, dpr = self._display_pixmap(rect.size().toSize(), False)
            pw, ph = rect.width() * dpr, rect.height() * dpr
            source = QRectF((scaled.width() - pw) / 2, (scaled.height() - ph) / 2, pw, ph)
            painter.drawPixmap(rect, scaled, source)

    def _draw_overlays(self, painter: QPainter, rect: QRectF):
        if (self._duration or self._counter) and not self._contain:
            scrim = QLinearGradient(0, rect.bottom() - 72, 0, rect.bottom())
            scrim.setColorAt(0, QColor(0, 0, 0, 0))
            scrim.setColorAt(1, QColor(0, 0, 0, 150))
            painter.save()
            clip = QPainterPath()
            clip.addRoundedRect(rect, self.RADIUS, self.RADIUS)
            painter.setClipPath(clip)
            painter.fillRect(QRectF(rect.left(), rect.bottom() - 72, rect.width(), 72), scrim)
            painter.restore()
        if self._badge:
            badge_width = self._pill(painter, rect, self._badge, "top-right")
            if self._platform_name:
                self._platform_pill(painter, rect, badge_width)
        if self._duration:
            self._pill(painter, rect, self._duration, "bottom-left")
        if self._counter:
            self._pill(painter, rect, self._counter, "bottom-center")

    def _pill(self, painter: QPainter, rect: QRectF, text: str, where: str):
        font = QFont(self.font())
        font.setPixelSize(11)
        font.setBold(True)
        w = QFontMetrics(font).horizontalAdvance(text) + 22
        h, margin = 22, 12
        if where == "top-right":
            box = QRectF(rect.right() - margin - w, rect.top() + margin, w, h)
        elif where == "bottom-left":
            box = QRectF(rect.left() + margin, rect.bottom() - margin - h, w, h)
        else:
            box = QRectF(rect.center().x() - w / 2, rect.bottom() - margin - h, w, h)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(0, 0, 0, 150))
        painter.drawRoundedRect(box, h / 2, h / 2)
        painter.setPen(QColor("#f5f5f5"))
        painter.setFont(font)
        painter.drawText(box, Qt.AlignCenter, text)
        return int(w)

    def _platform_pill(self, painter: QPainter, rect: QRectF, badge_width: int):
        font = QFont(self.font())
        font.setPixelSize(11)
        font.setBold(True)
        icon_size = 14 if not self._platform_icon.isNull() else 0
        text_width = QFontMetrics(font).horizontalAdvance(self._platform_name)
        width = text_width + 20 + (icon_size + 6 if icon_size else 0)
        height, margin, gap = 22, 12, 7
        right = rect.right() - margin - badge_width - gap
        box = QRectF(right - width, rect.top() + margin, width, height)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(0, 0, 0, 165))
        painter.drawRoundedRect(box, height / 2, height / 2)
        text_rect = box.adjusted(10, 0, -10, 0)
        if icon_size:
            icon_rect = QRectF(box.left() + 8, box.center().y() - icon_size / 2, icon_size, icon_size)
            painter.drawPixmap(icon_rect, self._platform_icon, QRectF(self._platform_icon.rect()))
            text_rect.setLeft(icon_rect.right() + 5)
        painter.setPen(QColor("#f5f5f5"))
        painter.setFont(font)
        painter.drawText(text_rect, Qt.AlignCenter, self._platform_name)


class ThumbTile(QWidget):
    """بندانگشتی یک مورد در نوار پست چندتایی: کلیک = مرور، دایره‌ی گوشه = انتخاب."""

    SIZE = 58
    clicked = Signal(int)
    toggled = Signal(int)

    def __init__(self, index: int, pixmap: QPixmap, is_video: bool, parent=None):
        super().__init__(parent)
        self._index = index
        self._is_video = is_video
        self._current = False
        self._selected = True
        self._interactive = True
        self._hover = Smooth(self, 140)
        self._dim = Smooth(self, 200)   # تیره‌شدنِ موردهای انتخاب‌نشده
        self._cur = Smooth(self, 200)   # حاشیه‌ی مورد جاری
        self._state_set = False
        for smooth in (self._hover, self._dim, self._cur):
            smooth.changed.connect(lambda _v: self.update())
        self.setFixedSize(self.SIZE, self.SIZE)
        self.setCursor(Qt.PointingHandCursor)
        self._thumb = (
            pixmap.scaled(QSize(self.SIZE * 2, self.SIZE * 2), Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
            if not pixmap.isNull() else QPixmap()
        )

    def set_state(self, current: bool, selected: bool, interactive: bool):
        self._current, self._selected, self._interactive = current, selected, interactive
        dim, cur = (0.0 if selected else 1.0), (1.0 if current else 0.0)
        if self._state_set:
            self._dim.to(dim)
            self._cur.to(cur)
        else:  # اولین بار بدون انیمیشن
            self._dim.snap(dim)
            self._cur.snap(cur)
            self._state_set = True
        self.update()

    def enterEvent(self, event):
        self._hover.to(1)
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hover.to(0)
        super().leaveEvent(event)

    def _check_rect(self) -> QRect:
        return QRect(self.SIZE - 22, 5, 17, 17)

    def mousePressEvent(self, event):
        if event.button() != Qt.LeftButton:
            return
        if self._check_rect().adjusted(-4, -4, 4, 4).contains(event.position().toPoint()):
            if self._interactive:
                self.toggled.emit(self._index)
        else:
            self.clicked.emit(self._index)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        rect = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        shape = QPainterPath()
        shape.addRoundedRect(rect, 12, 12)
        painter.fillPath(shape, QColor("#141414"))

        painter.save()
        painter.setClipPath(shape)
        if not self._thumb.isNull():
            side = min(self._thumb.width(), self._thumb.height())
            source = QRectF((self._thumb.width() - side) / 2, (self._thumb.height() - side) / 2, side, side)
            painter.drawPixmap(rect, self._thumb, source)
        if self._dim.value > 0.01:
            painter.fillRect(rect, QColor(0, 0, 0, round(150 * self._dim.value)))
        painter.restore()

        painter.setBrush(Qt.NoBrush)
        edge = lerp_color(lerp_color(QColor("#2a2a2a"), QColor("#6a6a6a"), self._hover.value),
                          QColor("#f2f2f2"), self._cur.value)
        painter.setPen(QPen(edge, 1 + self._cur.value))
        painter.drawPath(shape)

        if self._is_video:  # مثلث پخش گوشه‌ی پایین
            tri = QPainterPath(QPointF(9, self.SIZE - 19))
            tri.lineTo(9, self.SIZE - 8)
            tri.lineTo(19, self.SIZE - 13.5)
            tri.closeSubpath()
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(255, 255, 255, 225))
            painter.drawPath(tri)

        check = QRectF(self._check_rect())
        painter.setPen(QPen(QColor(255, 255, 255, 140), 1.2) if not self._selected else Qt.NoPen)
        painter.setBrush(QColor("#f2f2f2") if self._selected else QColor(0, 0, 0, 110))
        painter.drawEllipse(check)
        if self._selected:
            painter.setPen(QPen(QColor("#0a0a0a"), 1.8, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            c = check.center()
            tick = QPainterPath(QPointF(c.x() - 3.2, c.y() + 0.2))
            tick.lineTo(c.x() - 0.8, c.y() + 2.6)
            tick.lineTo(c.x() + 3.4, c.y() - 2.4)
            painter.drawPath(tick)


class GalleryStrip(QScrollArea):
    tile_clicked = Signal(int)
    tile_toggled = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFrameShape(QFrame.NoFrame)
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setFixedHeight(ThumbTile.SIZE + 12)
        self.setLayoutDirection(Qt.LeftToRight)
        self.setStyleSheet(
            "QScrollArea { fydl_optsground: transparent; border: none; }"
            "QScrollArea > QWidget > QWidget { background: transparent; }"
        )
        self.viewport().setAutoFillBackground(False)

        body = QWidget()
        body.setAutoFillBackground(False)
        self._row = QHBoxLayout(body)
        self._row.setContentsMargins(0, 6, 0, 6)
        self._row.setSpacing(8)
        self.setWidget(body)
        self._tiles: list[ThumbTile] = []
        self._scroll_anim = PropertyAnimation(self.horizontalScrollBar(), b"value", self)
        self._scroll_anim.setDuration(240)
        self._scroll_anim.setEasingCurve(QEasingCurve.OutCubic)
        self._scroll_target = 0

    def set_items(self, items: list[dict], pixmaps: list[QPixmap]):
        for tile in self._tiles:
            tile.deleteLater()
        self._tiles.clear()
        while self._row.count():
            self._row.takeAt(0)
        for i, item in enumerate(items):
            tile = ThumbTile(i, pixmaps[i], item["kind"] == "video")
            tile.clicked.connect(self.tile_clicked)
            tile.toggled.connect(self.tile_toggled)
            self._row.addWidget(tile)
            self._tiles.append(tile)
        self._row.addStretch(1)

    def refresh(self, current: int, selected: set, interactive: bool):
        for i, tile in enumerate(self._tiles):
            tile.set_state(i == current, i in selected, interactive)
        if 0 <= current < len(self._tiles):
            self.ensureWidgetVisible(self._tiles[current], 24, 0)

    def wheelEvent(self, event):
        """اسکرول چرخ ماوس با حرکت نرم (چند چرخش پشت‌سرهم روی هدف جمع می‌شوند)."""
        bar = self.horizontalScrollBar()
        delta = event.angleDelta().y() + event.angleDelta().x()
        running = self._scroll_anim.state() == PropertyAnimation.Running
        base = self._scroll_target if running else bar.value()
        target = max(bar.minimum(), min(bar.maximum(), base - delta))
        self._scroll_target = target
        self._scroll_anim.stop()
        if animations_enabled():
            self._scroll_anim.setStartValue(bar.value())
            self._scroll_anim.setEndValue(target)
            self._scroll_anim.start()
        else:
            bar.setValue(target)
        event.accept()


class Segmented(QFrame):
    """کنترل چندگزینه‌ای (یکی انتخاب می‌شود) به شکل یک نوار گرد با نشانگر سفیدِ لغزنده."""

    changed = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("segTrack")
        self._layout = QHBoxLayout(self)
        self._layout.setContentsMargins(3, 3, 3, 3)
        self._layout.setSpacing(2)
        self._pill = PillController(self, 14)  # قبل از دکمه‌ها ساخته می‌شود تا زیرشان بماند
        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        self._buttons: dict[str, QPushButton] = {}
        self._group.buttonClicked.connect(self._on_clicked)

    def _on_clicked(self, button):
        self._pill.place(button, animate=True)
        # متن وقتی نشانگر وسط راه است عوض می‌شود تا هیچ‌وقت متن تیره روی زمینه‌ی تیره نماند
        QTimer.singleShot(110 if animations_enabled() else 0, self._sync_text)
        self.changed.emit(button.property("key"))

    def _sync_text(self):
        try:
            set_on_state(self._buttons.values(), self._group.checkedButton())
        except RuntimeError:
            pass

    def _sync(self, animate: bool = False):
        try:
            self._pill.place(self._group.checkedButton(), animate)
        except RuntimeError:
            return
        self._sync_text()

    def set_options(self, options: list[tuple[str, str]], current: str | None = None):
        self._clear()
        for key, label in options:
            button = make_button(label, "seg")
            button.setCheckable(True)
            button.setProperty("key", key)
            button.setFixedHeight(30)
            button.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            self._group.addButton(button)
            self._layout.addWidget(button)
            self._buttons[key] = button
        self.set_current(current or options[0][0])

    def _clear(self):
        for button in self._buttons.values():
            self._group.removeButton(button)
            self._layout.removeWidget(button)
            button.setParent(None)
            button.deleteLater()
        self._buttons.clear()

    def current(self) -> str:
        checked = self._group.checkedButton()
        return checked.property("key") if checked else ""

    def set_current(self, key: str, animate: bool = False):
        if key in self._buttons:
            self._buttons[key].setChecked(True)
            QTimer.singleShot(0, lambda: self._sync(animate))  # بعد از جاافتادن لی‌اوت

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._sync()

    def showEvent(self, event):
        super().showEvent(event)
        QTimer.singleShot(0, self._sync)

    def changeEvent(self, event):
        if event.type() == QEvent.EnabledChange:
            self._pill.refresh_color()
        super().changeEvent(event)


class ChipGrid(QWidget):
    """چیپ‌های هم‌عرض در شبکه‌ی ۴ستونه (برای کیفیت ویدیو) با نشانگر سفیدِ لغزنده."""

    changed = Signal(str)
    COLUMNS = 4

    def __init__(self, parent=None):
        super().__init__(parent)
        self._grid = QGridLayout(self)
        self._grid.setContentsMargins(0, 0, 0, 0)
        self._grid.setHorizontalSpacing(6)
        self._grid.setVerticalSpacing(6)
        self._pill = PillController(self, 15)
        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        self._buttons: dict[str, QPushButton] = {}
        self._group.buttonClicked.connect(self._on_clicked)

    def _on_clicked(self, button):
        self._pill.place(button, animate=True)
        QTimer.singleShot(110 if animations_enabled() else 0, self._sync_text)
        self.changed.emit(button.property("key"))

    def _sync_text(self):
        try:
            set_on_state(self._buttons.values(), self._group.checkedButton())
        except RuntimeError:
            pass

    def _sync(self, animate: bool = False):
        try:
            self._pill.place(self._group.checkedButton(), animate)
        except RuntimeError:
            return
        self._sync_text()

    def set_options(self, options: list[tuple[str, str]]):
        for button in self._buttons.values():
            self._group.removeButton(button)
            self._grid.removeWidget(button)
            button.setParent(None)
            button.deleteLater()
        self._buttons.clear()
        for position, (key, label) in enumerate(options):
            button = make_button(label, "chip")
            button.setCheckable(True)
            button.setProperty("key", key)
            button.setFixedHeight(30)
            button.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            self._group.addButton(button)
            self._grid.addWidget(button, position // self.COLUMNS, position % self.COLUMNS)
            self._buttons[key] = button
        for column in range(self.COLUMNS):
            self._grid.setColumnStretch(column, 1)
        if options:
            self._buttons[options[0][0]].setChecked(True)
        QTimer.singleShot(0, self._sync)  # بعد از جاافتادن لی‌اوت

    def current(self) -> str:
        checked = self._group.checkedButton()
        return checked.property("key") if checked else "best"

    def count(self) -> int:
        return len(self._buttons)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._sync()

    def showEvent(self, event):
        super().showEvent(event)
        QTimer.singleShot(0, self._sync)

    def changeEvent(self, event):
        if event.type() == QEvent.EnabledChange:
            self._pill.refresh_color()
        super().changeEvent(event)


class PlatformChip(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("platformChip")
        self.setFixedHeight(30)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 0, 12, 0)
        layout.setSpacing(8)
        self._icon = QLabel()
        self._name = QLabel()
        layout.addWidget(self._icon)
        layout.addWidget(self._name)
        self._sprite = QPixmap(abs_path("assets", "icons", "sup.png"))
        self.hide()

    def set_platform(self, name: str, icon_index: int | None):
        self._name.setText(name)
        if icon_index is not None and not self._sprite.isNull():
            x, y, w, h = ICON_SLICES[icon_index]
            self._icon.setPixmap(self._sprite.copy(x, y, w, h))
            self._icon.show()
        else:
            self._icon.hide()
        self.show()


# ---------- صفحه ----------
class DownloadPage(QWidget):
    back_requested = Signal()
    ERROR_CARD_WIDTH = 480
    PREVIEW_MAX_WIDTH = 400   # عرض ستون پیش‌نمایش (پنجره‌ی عریض‌تر آن را نمی‌کشد)
    OPTIONS_WIDTH = 330

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setLayoutDirection(Qt.RightToLeft)
        self.setStyleSheet(STYLE)

        self._url = ""
        self._info: dict | None = None
        self._items: list[dict] = []
        self._pixmaps: list[QPixmap] = []
        self._current = 0
        self._selected: set[int] = set()
        self._out_dir = default_download_dir()
        self._result_path: Path | None = None
        self._busy = False
        self._loading = False

        self._info_worker: InfoWorker | None = None
        self._download_worker: DownloadWorker | None = None
        self._threads: set = set()

        self._build_ui()
        self._show_empty()

    # ================= ساخت UI =================
    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(28, 22, 28, 24)
        root.setSpacing(10)

        header = QHBoxLayout()
        self.back_button = make_button("بازگشت", "ghost")
        self.back_button.clicked.connect(self.back_requested)
        self.platform_chip = PlatformChip()
        header.addStretch(1)
        header.addWidget(self.back_button)
        root.addLayout(header)

        self.stack = AnimatedStack()
        self.stack.addWidget(self._build_empty_view())    # 0
        self.stack.addWidget(self._build_content_view())  # 1
        self.stack.addWidget(self._build_error_view())    # 2
        root.addWidget(self.stack, 1)

    @staticmethod
    def _section(title: str, body: QWidget) -> tuple[QWidget, QLabel]:
        box = QWidget()
        layout = QVBoxLayout(box)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        label = QLabel(title)
        label.setObjectName("sectionLabel")
        layout.addWidget(label)
        layout.addWidget(body)
        return box, label

    @staticmethod
    def _centered(widget_stack: QVBoxLayout) -> QWidget:
        view = QWidget()
        view.setLayout(widget_stack)
        return view

    def _build_empty_view(self) -> QWidget:
        layout = QVBoxLayout()
        layout.setSpacing(10)
        layout.addStretch(2)

        logo = QLabel()
        logo.setAlignment(Qt.AlignCenter)
        brand = QPixmap(abs_path("assets", "icons", "brand.png"))
        if not brand.isNull():
            brand = brand.scaledToWidth(64, Qt.SmoothTransformation)
            faded = QPixmap(brand.size())
            faded.fill(Qt.transparent)
            painter = QPainter(faded)
            painter.setOpacity(0.28)
            painter.drawPixmap(0, 0, brand)
            painter.end()
            logo.setPixmap(faded)
        title = QLabel("هنوز لینکی وارد نشده")
        title.setObjectName("hugeTitle")
        title.setAlignment(Qt.AlignCenter)
        hint = QLabel("لینک ویدیو یا عکس را در صفحه‌ی اصلی وارد کن تا اینجا آماده‌ی دانلود شود.")
        hint.setObjectName("dimText")
        hint.setAlignment(Qt.AlignCenter)
        hint.setWordWrap(True)
        go_home = make_button("رفتن به صفحه‌ی اصلی", "ghost")
        go_home.clicked.connect(self.back_requested)

        layout.addWidget(logo)
        layout.addSpacing(6)
        layout.addWidget(title)
        layout.addWidget(hint)
        layout.addSpacing(10)
        layout.addWidget(go_home, 0, Qt.AlignHCenter)
        layout.addStretch(3)
        return self._centered(layout)

    def _build_error_view(self) -> QWidget:
        outer = QVBoxLayout()
        outer.addStretch(2)

        card = QFrame()
        card.setObjectName("card")
        card.setFixedWidth(self.ERROR_CARD_WIDTH)
        inner = QVBoxLayout(card)
        inner.setContentsMargins(28, 28, 28, 24)
        inner.setSpacing(12)

        glyph = QLabel("!")
        glyph.setObjectName("errorGlyph")
        glyph.setFixedSize(52, 52)
        glyph.setAlignment(Qt.AlignCenter)
        title = QLabel("دریافت اطلاعات انجام نشد")
        title.setObjectName("hugeTitle")
        title.setAlignment(Qt.AlignCenter)
        self.error_label = QLabel()
        self.error_label.setObjectName("errorText")
        self.error_label.setWordWrap(True)
        self.error_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.hint_label = QLabel()
        self.hint_label.setObjectName("dimText")
        self.hint_label.setWordWrap(True)
        self.hint_label.setLayoutDirection(Qt.RightToLeft)
        self.hint_label.setTextInteractionFlags(Qt.TextSelectableByMouse)

        buttons = QHBoxLayout()
        buttons.setSpacing(10)
        retry = make_button("تلاش دوباره", "primarySmall")
        retry.clicked.connect(lambda: self._url and self.load_url(self._url))
        back = make_button("بازگشت", "ghost")
        back.clicked.connect(self.back_requested)
        buttons.addStretch(1)
        buttons.addWidget(retry)
        buttons.addWidget(back)
        buttons.addStretch(1)

        inner.addWidget(glyph, 0, Qt.AlignHCenter)
        inner.addWidget(title)
        inner.addWidget(self.error_label)
        inner.addWidget(self.hint_label)
        inner.addSpacing(6)
        inner.addLayout(buttons)

        outer.addWidget(card, 0, Qt.AlignHCenter)
        outer.addStretch(3)
        return self._centered(outer)

    def _build_content_view(self) -> QWidget:
        row_host = QWidget()
        row_host.setMaximumWidth(self.PREVIEW_MAX_WIDTH + 22 + self.OPTIONS_WIDTH)
        row = QHBoxLayout(row_host)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(22)
        row.addWidget(self._build_preview_column(), 1)
        row.addWidget(self._build_options_card())

        centered = QHBoxLayout()
        centered.setContentsMargins(0, 0, 0, 0)
        centered.addStretch(1)
        centered.addWidget(row_host, 100)
        centered.addStretch(1)

        outer = QVBoxLayout()
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addStretch(2)
        outer.addLayout(centered)
        outer.addStretch(3)
        return self._centered(outer)

    def _build_preview_column(self) -> QWidget:
        column = QWidget()
        column.setMaximumWidth(self.PREVIEW_MAX_WIDTH)
        layout = QVBoxLayout(column)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        self.preview = PreviewWidget()
        self.preview.previous_requested.connect(lambda: self._step(-1))
        self.preview.next_requested.connect(lambda: self._step(1))

        self.title_label = QLabel()
        self.title_label.setObjectName("titleLabel")
        self.title_label.setWordWrap(True)
        self.title_label.setMaximumHeight(72)
        self.meta_label = QLabel()
        self.meta_label.setObjectName("metaLabel")
        self.meta_label.setWordWrap(True)

        self.skeleton_title = Skeleton(16, 8)
        self.skeleton_title_short = Skeleton(16, 8)
        self.skeleton_title_short.setMaximumWidth(150)
        self.skeleton_meta = Skeleton(11, 6)
        self.skeleton_meta.setMaximumWidth(220)
        self._skeletons = (self.skeleton_title, self.skeleton_title_short, self.skeleton_meta)

        text_block = QVBoxLayout()
        text_block.setSpacing(6)
        for widget in (self.title_label, self.meta_label, *self._skeletons):
            text_block.addWidget(widget)

        self.selection_row = QWidget()
        sel = QHBoxLayout(self.selection_row)
        sel.setContentsMargins(0, 0, 0, 0)
        sel.setSpacing(4)
        self.selection_label = QLabel()
        self.selection_label.setObjectName("metaLabel")
        self.select_all_button = make_button("همه", "link")
        self.select_none_button = make_button("هیچ", "link")
        self.select_all_button.clicked.connect(lambda: self._set_selection(set(range(len(self._items)))))
        self.select_none_button.clicked.connect(lambda: self._set_selection(set()))
        sel.addWidget(self.selection_label)
        sel.addStretch(1)
        sel.addWidget(self.select_all_button)
        sel.addWidget(self.select_none_button)

        self.strip = GalleryStrip()
        self.strip.tile_clicked.connect(self._show_item)
        self.strip.tile_toggled.connect(self._toggle_item)

        layout.addWidget(self.preview)
        layout.addSpacing(2)
        layout.addLayout(text_block)
        layout.addWidget(self.selection_row)
        layout.addWidget(self.strip)
        layout.addStretch(1)
        return column

    def _build_options_card(self) -> QWidget:
        card = QFrame()
        card.setObjectName("card")
        card.setFixedWidth(self.OPTIONS_WIDTH)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(14)

        self.type_segment = Segmented()
        self.type_segment.changed.connect(lambda _key: self._refresh_options())
        self.type_section, self.type_title = self._section("نوع دانلود", self.type_segment)

        self.quality_grid = ChipGrid()
        self.quality_grid.changed.connect(lambda _key: self._update_size_label())
        self.quality_section, _ = self._section("کیفیت", self.quality_grid)

        self.note_label = QLabel()
        self.note_label.setObjectName("noteLabel")
        self.note_label.setWordWrap(True)
        self.warn_label = QLabel()
        self.warn_label.setObjectName("warnLabel")
        self.warn_label.setWordWrap(True)

        path_row = QWidget()
        path_layout = QHBoxLayout(path_row)
        path_layout.setContentsMargins(0, 0, 0, 0)
        path_layout.setSpacing(10)
        self.path_label = ElidedLabel(Qt.ElideMiddle)
        self.path_label.setObjectName("pathLabel")
        self.path_label.setLayoutDirection(Qt.LeftToRight)
        self.path_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.change_folder_button = make_button("تغییر", "ghostSmall")
        self.change_folder_button.clicked.connect(self._choose_folder)
        path_layout.addWidget(self.path_label, 1)
        path_layout.addWidget(self.change_folder_button)
        self.path_label.set_full_text(str(self._out_dir))
        self.folder_section, _ = self._section("محل ذخیره", path_row)

        # پیشرفت
        self.progress_widget = QWidget()
        pv = QVBoxLayout(self.progress_widget)
        pv.setContentsMargins(0, 0, 0, 0)
        pv.setSpacing(8)
        status_row = QHBoxLayout()
        self.status_label = QLabel()
        self.status_label.setObjectName("statusLabel")
        self.status_label.setWordWrap(True)
        self.percent_label = QLabel("")
        self.percent_label.setObjectName("percentLabel")
        status_row.addWidget(self.status_label, 1)
        status_row.addWidget(self.percent_label)
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setTextVisible(False)
        self._progress_anim = PropertyAnimation(self.progress_bar, b"value", self)
        self._progress_anim.setDuration(260)
        self._progress_anim.setEasingCurve(QEasingCurve.OutCubic)
        pv.addLayout(status_row)
        pv.addWidget(self.progress_bar)

        # نتیجه
        self.result_widget = QWidget()
        rv = QHBoxLayout(self.result_widget)
        rv.setContentsMargins(0, 0, 0, 0)
        rv.setSpacing(10)
        self.result_label = ElidedLabel(Qt.ElideMiddle)
        self.result_label.setStyleSheet(f"color: {GOOD}; font-size: 12px;")
        self.open_button = make_button("نمایش در پوشه", "ghostSmall")
        self.open_button.clicked.connect(self._reveal_result)
        rv.addWidget(self.result_label, 1)
        rv.addWidget(self.open_button)

        self.size_label = QLabel("حجم تقریبی: —")
        self.size_label.setObjectName("metaLabel")
        self.size_label.setAlignment(Qt.AlignCenter)
        self.primary_button = make_button("دانلود", "primary")
        self.primary_button.clicked.connect(self._start_download)
        self.cancel_button = make_button("لغو دانلود", "ghostWide")
        self.cancel_button.clicked.connect(self._cancel_download)

        for widget in (self.type_section, self.quality_section, self.note_label, self.warn_label,
                       self.folder_section):
            layout.addWidget(widget)
        layout.addStretch(1)
        layout.addWidget(self.progress_widget)
        layout.addWidget(self.result_widget)
        layout.addWidget(self.size_label)
        layout.addWidget(self.primary_button)
        layout.addWidget(self.cancel_button)

        self.progress_widget.hide()
        self.result_widget.hide()
        self.cancel_button.hide()
        return card

    # ================= نمایش حالت‌ها =================
    def _show_empty(self):
        self.platform_chip.hide()
        self.stack.setCurrentIndex(0)

    def _show_error(self, message: str):
        raw, _, hint = message.partition("\n\n")
        raw = raw if len(raw) <= 500 else raw[:500] + "…"
        set_auto_text(self.error_label, raw)
        self.hint_label.setText(hint)
        self.hint_label.setVisible(bool(hint))
        inner_width = self.ERROR_CARD_WIDTH - 56
        for label in (self.error_label, self.hint_label):
            label.setFixedHeight(label.heightForWidth(inner_width) + 2)
        self.stack.setCurrentIndex(2)

    def _enter_loading(self):
        self._loading = True
        self._info, self._items, self._pixmaps = None, [], []
        self._result_path = None
        self.stack.setCurrentIndex(1)

        self.preview.set_loading()
        self.title_label.hide()
        self.meta_label.hide()
        for skeleton in self._skeletons:
            skeleton.show()
            skeleton.start_shimmer()
        self.selection_row.hide()
        self.strip.hide()

        self.type_title.setText("نوع دانلود")
        self.type_segment.set_options(
            [("av", "ویدیو"), ("audio", "فقط صدا"), ("video", "بدون صدا"), ("thumb", "کاور")])
        self.quality_grid.set_options([("best", "بهترین")])
        self.progress_widget.hide()
        self.result_widget.hide()
        self._refresh_options()
        self._apply_enabled()

    # ================= دریافت اطلاعات =================
    def load_url(self, url: str):
        url = url.strip()
        if not url:
            self._show_empty()
            return
        if "://" not in url:
            url = "https://" + url

        self._cancel_download(silent=True)
        self._url = url
        platform_name, platform_icon = detect_platform(url)
        self.preview.set_platform(platform_name, platform_icon, self.platform_chip._sprite)
        self._enter_loading()

        worker = InfoWorker(url, self)
        self._info_worker = worker
        worker.done.connect(self._on_info)
        worker.failed.connect(self._on_info_failed)
        self._start(worker)

    def _on_info(self, info):
        if self.sender() is not self._info_worker:
            return  # نتیجه‌ی یک درخواست قدیمی
        self._loading = False
        for skeleton in self._skeletons:
            skeleton.stop_shimmer()
            skeleton.hide()

        self._info = info
        self._items = info["items"]
        self._pixmaps = []
        for item in self._items:
            pixmap = QPixmap()
            if item.get("thumb_bytes"):
                pixmap.loadFromData(item["thumb_bytes"])
            self._pixmaps.append(pixmap)
        self._current = 0
        self._selected = set(range(len(self._items)))

        title = (info.get("title") or "بدون عنوان").strip()
        set_auto_text(self.title_label, title if len(title) <= 140 else title[:140] + "…")
        self.title_label.show()
        fade_in(self.title_label, 280)
        self.meta_label.setLayoutDirection(Qt.RightToLeft)
        title_rtl = is_rtl_text(title)
        self.meta_label.setAlignment((Qt.AlignRight if title_rtl else Qt.AlignLeft) | Qt.AlignTop)
        self.meta_label.setText(self._meta_text())
        self.meta_label.show()
        fade_in(self.meta_label, 280, 70)

        multi = len(self._items) > 1
        self.selection_row.setVisible(multi)
        self.strip.setVisible(multi)
        if multi:
            fade_in(self.selection_row, 260, 110)
            fade_in(self.strip, 300, 150)
        if multi:
            self.strip.set_items(self._items, self._pixmaps)

        self._configure_options()
        self._show_item(0)
        self._apply_enabled()

    def _on_info_failed(self, message: str):
        if self.sender() is not self._info_worker:
            return
        self._loading = False
        for skeleton in self._skeletons:
            skeleton.stop_shimmer()
        self.preview.stop_shimmer()
        self._show_error(message)

    # ================= محتوای آماده =================
    def _kind(self) -> str:
        return self._info["kind"] if self._info else "video"

    def _single_video(self) -> bool:
        return self._kind() == "video" and len(self._items) == 1

    def _meta_text(self) -> str:
        """هر تکه‌ی لاتین با isolate (LRI…PDI) جدا می‌شود تا ترتیب جمله‌ی فارسی به‌هم نریزد."""
        def ltr(text: str) -> str:
            return f"\u2066{text}\u2069"

        info, items = self._info, self._items
        parts = []
        if info.get("uploader"):
            parts.append(ltr(info["uploader"]))
        if len(items) > 1:
            photos = sum(1 for i in items if i["kind"] == "image")
            videos = len(items) - photos
            bits = ([f"{fa(photos)} عکس"] if photos else []) + ([f"{fa(videos)} ویدیو"] if videos else [])
            parts.append(" و ".join(bits))
        else:
            item = items[0]
            if item["kind"] == "video":
                if item["duration"]:
                    parts.append(ltr(fmt_duration(item["duration"])))
                if item["heights"]:
                    parts.append(ltr(f"{item['heights'][0]}p"))
            else:
                if item["width"]:
                    parts.append(ltr(f"{item['width']}×{item['height']}"))
                if item["size"]:
                    parts.append(ltr(fmt_size(item["size"])))
        return "  ·  ".join(parts)

    def _configure_options(self):
        kind, multi = self._kind(), len(self._items) > 1
        if self._single_video():
            self.type_section.show()
            self.type_title.setText("نوع دانلود")
            self.type_segment.set_options(
                [("av", "ویدیو"), ("audio", "فقط صدا"), ("video", "بدون صدا"), ("thumb", "کاور")])
            self.quality_grid.set_options(self._quality_options(self._items[0]["heights"]))
        elif kind == "video":  # چند ویدیو: همه با بهترین کیفیت
            self.type_section.hide()
        else:
            self.type_section.show()
            self.type_title.setText("فرمت ذخیره" if kind == "image" else "فرمت عکس‌ها")
            self.type_segment.set_options(
                [("original", "اصلی"), ("jpg", "JPG"), ("png", "PNG"), ("webp", "WEBP")])
        self._refresh_options()
        self._update_selection_ui()
        self._update_size_label()

    @staticmethod
    def _quality_options(heights: list[int]) -> list[tuple[str, str]]:
        options = [("best", "بهترین")]
        ladder = [h for h in QUALITY_LADDER if any(abs(h - x) <= 4 for x in heights)] or heights[:4]
        seen = set()
        for h in ladder[:7]:
            if h in seen:
                continue
            seen.add(h)
            label = {2160: "4K", 1440: "2K"}.get(h, f"{h}p")
            options.append((str(h), label))
        return options

    def _refresh_options(self):
        """نمایش/پنهان‌سازی بخش‌ها و متن‌های توضیحی بر اساس نوع و حالت."""
        kind = self._kind()
        has_ffmpeg = shutil.which("ffmpeg") is not None
        note, warn = "", ""

        if self._loading or not self._items:
            set_visible_animated(self.quality_section, False)
        elif self._single_video():
            mode = self.type_segment.current() or "av"
            set_visible_animated(self.quality_section,
                                 mode in ("av", "video") and self.quality_grid.count() > 1)
            if mode == "av":
                note = "ویدیو و صدا با هم، به‌صورت یک فایل MP4"
                if not has_ffmpeg:
                    warn = ("ffmpeg نصب نیست؛ کیفیت‌های بالا دانلود نمی‌شوند و "
                            "حداکثر کیفیتِ تک‌فایلی گرفته می‌شود.")
            elif mode == "audio":
                note = "ذخیره به‌صورت MP3 با کیفیت ۱۹۲ kbps" if has_ffmpeg else ""
                if not has_ffmpeg:
                    warn = "ffmpeg نصب نیست؛ صدا بدون تبدیل به MP3 و با فرمت اصلی ذخیره می‌شود."
            elif mode == "video":
                note = "فقط تصویر، بدون صدا"
                if not has_ffmpeg:
                    warn = "ffmpeg نصب نیست؛ کیفیت‌های بالا ممکن است در دسترس نباشند."
            else:
                note = "تصویر کاور ویدیو به‌صورت JPG ذخیره می‌شود"
        else:
            set_visible_animated(self.quality_section, False)
            if kind == "video":
                note = "همه‌ی ویدیوها با بهترین کیفیت دانلود می‌شوند"
            else:
                fmt = self.type_segment.current()
                note = ("عکس با همان کیفیت و فرمت اصلی ذخیره می‌شود" if fmt in ("original", "")
                        else f"عکس‌ها به {fmt.upper()} تبدیل می‌شوند")
                if kind == "mixed":
                    note += "؛ ویدیوها با بهترین کیفیت دانلود می‌شوند"
        self._set_hint_text(self.note_label, note)
        self._set_hint_text(self.warn_label, warn)
        self._update_primary()
        self._update_size_label()

    @staticmethod
    def _set_hint_text(label: QLabel, text: str):
        """متن راهنما را عوض می‌کند؛ ظاهر/ناپدیدشدن با انیمیشن ارتفاع، تغییر متن با محو."""
        was_visible, changed = logically_visible(label), label.text() != text
        label.setText(text)
        set_visible_animated(label, bool(text))
        if was_visible and text and changed:
            fade_in(label, 200)

    def _update_primary(self):
        if self._loading:
            self.primary_button.setText("در حال دریافت اطلاعات")
            self.primary_button.setEnabled(False)
            return
        if self._single_video():
            text = {"av": "دانلود ویدیو", "audio": "دانلود صدا", "video": "دانلود ویدیو (بدون صدا)",
                    "thumb": "ذخیره‌ی کاور"}.get(self.type_segment.current(), "دانلود")
        elif len(self._items) == 1:
            text = "دانلود عکس"
        else:
            text = f"دانلود {fa(len(self._selected))} مورد"
        self.primary_button.setText(text)
        self.primary_button.setEnabled(bool(self._items) and (self._single_video() or len(self._items) == 1
                                                              or bool(self._selected)))

    # --- پیش‌نمایش و انتخاب ---
    def _show_item(self, index: int):
        if not (0 <= index < len(self._items)):
            return
        self._current = index
        item, multi = self._items[index], len(self._items) > 1
        is_video = item["kind"] == "video"
        self.preview.set_media(
            self._pixmaps[index],
            contain=not is_video,
            badge="ویدیو" if is_video else "عکس",
            duration=fmt_duration(item["duration"]) if is_video and item["duration"] else "",
            counter=f"{fa(index + 1)} / {fa(len(self._items))}" if multi else "",
        )
        self.preview.set_navigation(multi and index > 0, multi and index < len(self._items) - 1)
        self.strip.refresh(self._current, self._selected, not self._busy)

    def _step(self, delta: int):
        self._show_item(self._current + delta)

    def _toggle_item(self, index: int):
        if self._busy:
            return
        self._set_selection(self._selected ^ {index})

    def _set_selection(self, selected: set):
        if self._busy:
            return
        self._selected = selected
        self._update_selection_ui()

    def _update_selection_ui(self):
        total = len(self._items)
        self.selection_label.setText(f"{fa(len(self._selected))} از {fa(total)} مورد انتخاب شده")
        self.strip.refresh(self._current, self._selected, not self._busy)
        self._update_primary()
        self._update_size_label()

    def _estimated_download_size(self) -> int | None:
        if not self._info or not self._items:
            return None
        kind = self._kind()
        if self._single_video():
            item = self._items[0]
            mode = self.type_segment.current() or "av"
            if mode == "thumb":
                return len(item.get("thumb_bytes") or self._info.get("thumb_bytes") or b"") or None
            if mode == "audio":
                return item.get("audio_size") or None
            sizes = item.get("sizes_av" if mode == "av" else "sizes_video") or {}
            quality = self.quality_grid.current()
            if quality == "best":
                return sizes.get(max(sizes)) if sizes else None
            return sizes.get(int(quality)) or None

        indexes = sorted(self._selected) if len(self._items) > 1 else [0]
        if not indexes:
            return 0
        total = 0
        known = False
        for index in indexes:
            item = self._items[index]
            if item["kind"] == "image":
                size = item.get("size") or 0
            else:
                sizes = item.get("sizes_av") or {}
                size = sizes.get(max(sizes)) if sizes else 0
            total += size
            known = known or bool(size)
        return total if known else None

    def _update_size_label(self):
        if not hasattr(self, "size_label"):
            return
        size = self._estimated_download_size()
        if size is None:
            self.size_label.setText("حجم تقریبی: نامشخص")
        else:
            self.size_label.setText(f"حجم تقریبی: {fa(fmt_size(size))}")

    # ================= دانلود =================
    def _start_download(self):
        if not self._info or self._busy:
            return
        info, items = self._info, self._items
        single_video = self._single_video()

        mode, quality, image_format, selected = "av", None, "original", None
        if single_video:
            mode = self.type_segment.current() or "av"
            if mode in ("av", "video"):
                chosen = self.quality_grid.current()
                quality = None if chosen == "best" else int(chosen)
        else:
            selected = sorted(self._selected)
            if self._kind() != "video":
                image_format = self.type_segment.current() or "original"

        self._result_path = None
        worker = DownloadWorker(self._url, mode, quality, self._out_dir, info,
                                selected, image_format, self)
        self._download_worker = worker
        worker.progress.connect(self._on_progress)
        worker.status.connect(self._on_status)
        worker.done.connect(self._on_download_done)
        worker.failed.connect(self._on_download_failed)

        self._busy = True
        self.result_widget.hide()
        self.status_label.setStyleSheet("")
        self.status_label.setText("در حال شروع دانلود...")
        self.percent_label.setText(fa("0٪"))
        self.progress_bar.setValue(0)
        self.progress_widget.show()
        fade_in(self.progress_widget, 240)
        self.progress_bar.show()
        self._apply_enabled()
        self._start(worker)

    def _cancel_download(self, silent: bool = False):
        worker = self._download_worker
        if worker is None:
            return
        worker.cancel()
        self._download_worker = None
        self._busy = False
        if not silent:
            self.progress_widget.hide()
            self._apply_enabled()

    def _on_progress(self, value: int):
        if self.sender() is not self._download_worker:
            return
        self._progress_anim.stop()
        self._progress_anim.setStartValue(self.progress_bar.value())
        self._progress_anim.setEndValue(value)
        self._progress_anim.start()
        self.percent_label.setText(fa(f"{value}٪"))

    def _on_status(self, text: str):
        if self.sender() is self._download_worker:
            self.status_label.setText(text)

    def _on_download_done(self, path: str):
        worker = self.sender()
        if worker is not self._download_worker:
            return
        self._busy = False
        self._result_path = Path(path)
        count = len(worker.saved_paths)

        self.progress_widget.hide()
        self.result_label.set_full_text(
            f"✓  {fa(count)} فایل ذخیره شد" if count > 1 else f"✓  {self._result_path.name}")
        self.result_widget.show()
        fade_in(self.result_widget, 320)
        self._apply_enabled()

    def _on_download_failed(self, message: str):
        if self.sender() is not self._download_worker:
            return
        self._busy = False
        short = message if len(message) <= 260 else message[:260] + "…"
        self.status_label.setStyleSheet(f"color: {BAD};")
        self.status_label.setText(short)
        self.status_label.setToolTip(message)
        self.percent_label.setText("")
        self.progress_bar.hide()
        self.progress_widget.show()
        fade_in(self.progress_widget, 240)
        self._apply_enabled()

    def _apply_enabled(self):
        """فعال/غیرفعال کردن کنترل‌ها بر اساس حالت (در حال دریافت / در حال دانلود)."""
        locked = self._busy or self._loading
        self.type_segment.setEnabled(not locked)
        self.quality_grid.setEnabled(not locked)
        self.change_folder_button.setEnabled(not locked)
        self.select_all_button.setEnabled(not locked)
        self.select_none_button.setEnabled(not locked)
        self.strip.refresh(self._current, self._selected, not locked)

        self.size_label.setVisible(not self._busy)
        for button, show in ((self.primary_button, not self._busy), (self.cancel_button, self._busy)):
            was_visible = button.isVisible()
            button.setVisible(show)
            if show and not was_visible:
                fade_in(button, 220)
        self._update_primary()

    # ================= پوشه =================
    def _choose_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "انتخاب پوشه‌ی ذخیره", str(self._out_dir))
        if folder:
            self._out_dir = Path(folder)
            self.path_label.set_full_text(folder)

    def _reveal_result(self):
        path = self._result_path
        if path is None:
            return
        try:
            if path.is_file() and sys.platform == "win32":
                subprocess.Popen(["explorer", "/select,", str(path)])
                return
            if path.is_file() and sys.platform == "darwin":
                subprocess.Popen(["open", "-R", str(path)])
                return
        except OSError:
            pass
        folder = path.parent if path.is_file() else path
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder)))

    # ================= مدیریت thread ها =================
    def _start(self, worker):
        self._threads.add(worker)
        worker.finished.connect(lambda w=worker: self._threads.discard(w))
        worker.start()

    def shutdown(self):
        """هنگام بستن برنامه: دانلود جاری لغو و thread ها منتظر پایان می‌مانند."""
        if self._download_worker is not None:
            self._download_worker.cancel()
        for worker in list(self._threads):
            worker.wait(3000)
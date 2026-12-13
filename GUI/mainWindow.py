"""پنجره‌ی اصلی ویدا: بدون فریم، با نوار عنوان سفارشی، سایدبار و پس‌زمینه‌ی تصویری."""

import sys
from dataclasses import dataclass
from enum import IntEnum
from functools import lru_cache
from typing import Callable

from PySide6.QtCore import QEasingCurve, QEvent, QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import (
    QColor,
    QIcon,
    QMouseEvent,
    QPainter,
    QPainterPath,
    QPalette,
    QPen,
    QPixmap,
)
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizeGrip,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from GUI.pages.download_page import DownloadPage
from GUI.pages.home_page import BASE_WINDOW_SIZE, HomePage
from library.animation.anim import (
    AnimatedStack, Smooth, animations_enabled, enable_native_window_animations,
)
from library.animation.engine import PropertyAnimation
from library.paths.paths import abs_path

# ---------- مسیر دارایی‌ها ----------
BG_ICON = "assets/icons/bg.png"
BRAND_ICON = "assets/icons/brand.ico"
MINIMIZE_ICON = "assets/icons/minus.png"
MAXIMIZE_ICON = "assets/icons/maximize.png"
CLOSE_ICON = "assets/icons/close.png"

# ---------- ابعاد و رنگ‌ها (مطابق طرح 1073×650) ----------
MIN_WINDOW_SIZE = QSize(820, 560)
WINDOW_RADIUS = 15
PAGE_CORNER_RADIUS = 20
BORDER_COLOR = "#222222"
BASE_COLOR = "#000000"

SIDEBAR_WIDTH = 62
NAVBAR_HEIGHT = 50
NAV_BUTTON_SIZE = 40
NAV_BUTTON_SPACING = 11
NAV_TOP_GAP = 110          # فاصله‌ی اولین دکمه‌ی سایدبار تا زیر نوار عنوان

BRAND_SIZE = QSize(29, 29)
CONTROL_BUTTON_SIZE = QSize(42, 42)
CONTROL_ICON_SIZE = QSize(12, 12)
RESIZE_GRIP_SIZE = 16


@lru_cache(maxsize=None)
def load_pixmap(relative_path: str) -> QPixmap:
    """هر تصویر فقط یک‌بار از دیسک خوانده می‌شود (بعد از ساخته‌شدن QApplication صدا بزن)."""
    return QPixmap(abs_path(*relative_path.split("/")))


def load_icon(relative_path: str) -> QIcon:
    return QIcon(load_pixmap(relative_path))


class Page(IntEnum):
    HOME = 0
    DOWNLOADS = 1


@dataclass(frozen=True)
class NavItem:
    page: Page
    object_name: str
    icon_path: str
    checked_icon_path: str


NAV_ITEMS = (
    NavItem(Page.HOME, "homeButton",
            "assets/icons/home.png", "assets/icons/home_toggled.png"),
    NavItem(Page.DOWNLOADS, "downloadsButton",
            "assets/icons/downloads.png", "assets/icons/downloads_toggled.png"),
)


class IconButton(QPushButton):
    """دکمه‌ی تخت که خودش آیکون را می‌کشد و نیازی به استایل‌شیت ندارد.
    اگر checked_icon داده شود دکمه checkable می‌شود و آیکونش با یک محو نرم عوض می‌شود.
    هاور: بزرگ‌شدن نرم (hover_scale) و/یا پس‌زمینه‌ی گرد (hover_bg)؛ کلیک: کمی جمع‌شدن."""

    def __init__(self, icon_path: str, size: QSize, checked_icon_path: str | None = None,
                 hover_bg: QColor | None = None, hover_scale: float = 1.0,
                 idle_opacity: float = 1.0, parent=None):
        super().__init__(parent)

        self._icon = load_pixmap(icon_path)
        self._checked_icon = load_pixmap(checked_icon_path) if checked_icon_path else None
        self._hover_bg = hover_bg
        self._hover_scale = hover_scale
        self._idle_opacity = idle_opacity

        self._hover = Smooth(self, 150)
        self._press = Smooth(self, 90)
        self._checked_t = Smooth(self, 200)
        for smooth in (self._hover, self._press, self._checked_t):
            smooth.changed.connect(lambda _v: self.update())

        self.setFixedSize(size)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.NoFocus)
        self.setCheckable(self._checked_icon is not None)
        if self._checked_icon is not None:
            self.toggled.connect(lambda checked: self._checked_t.to(1.0 if checked else 0.0))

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

    def _draw(self, painter: QPainter, pixmap: QPixmap, opacity: float):
        if opacity <= 0.003:
            return
        dpr = pixmap.devicePixelRatio()
        w, h = pixmap.width() / dpr, pixmap.height() / dpr
        painter.setOpacity(opacity)
        painter.drawPixmap(QPointF(-w / 2, -h / 2), pixmap)

    def paintEvent(self, event):
        hover, press, checked = self._hover.value, self._press.value, self._checked_t.value

        painter = QPainter(self)
        painter.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)

        if self._hover_bg is not None and hover > 0.01:
            color = QColor(self._hover_bg)
            color.setAlphaF(color.alphaF() * hover)
            painter.setPen(Qt.NoPen)
            painter.setBrush(color)
            painter.drawRoundedRect(QRectF(self.rect()).adjusted(1, 2, -1, -2), 6, 0)

        scale = 1.0
        if self._hover_scale != 1.0:
            scale = 1 + (self._hover_scale - 1) * hover - 0.08 * press
        opacity = self._idle_opacity + (1 - self._idle_opacity) * hover

        painter.translate(self.width() / 2, self.height() / 2)
        painter.scale(scale, scale)
        if self._checked_icon is None:
            self._draw(painter, self._icon, opacity)
        else:
            self._draw(painter, self._icon, opacity * (1 - checked))
            self._draw(painter, self._checked_icon, opacity * checked)
        painter.end()


class DraggableFrame(QFrame):
    """فریمی که با کشیدن آن، پنجره‌ی اصلی جابه‌جا می‌شود."""

    doubleClicked = Signal()

    def mousePressEvent(self, event: QMouseEvent):
        if event.button() == Qt.LeftButton:
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent):
        if event.buttons() & Qt.LeftButton:
            handle = self.window().windowHandle()
            if handle is not None:
                handle.startSystemMove()
            event.accept()
        else:
            super().mouseMoveEvent(event)

    def mouseDoubleClickEvent(self, event: QMouseEvent):
        if event.button() == Qt.LeftButton:
            self.doubleClicked.emit()
            event.accept()
        else:
            super().mouseDoubleClickEvent(event)


class BackgroundFrame(QFrame):
    """فریم گوشه‌گرد با تصویر پس‌زمینه (cover) و حاشیه.
    نتیجه برای هر (اندازه، DPR) فقط یک‌بار رندر می‌شود و بعد هر repaint یک drawPixmap است."""

    def __init__(self, image_path: str, corner_radius: int, border_color: str,
                 fallback_color: str, parent=None):
        super().__init__(parent)
        self._source = load_pixmap(image_path)
        self._corner_radius = corner_radius
        self._border_color = QColor(border_color)
        self._fallback_color = QColor(fallback_color)
        self._cache: QPixmap | None = None
        self._cache_key = None

    def set_corner_radius(self, radius: int):
        if radius != self._corner_radius:
            self._corner_radius = radius
            self._cache_key = None
            self.update()

    def paintEvent(self, event):
        self._ensure_cache()
        if self._cache is None:
            return
        painter = QPainter(self)
        painter.drawPixmap(0, 0, self._cache)
        painter.end()

    def _ensure_cache(self):
        dpr = self.devicePixelRatioF()
        key = (self.width(), self.height(), dpr, self._corner_radius)
        if key == self._cache_key:
            return
        self._cache_key = key
        self._cache = self._render(*key) if self.width() > 0 and self.height() > 0 else None

    def _render(self, width: int, height: int, dpr: float, radius: int) -> QPixmap:
        pw, ph = round(width * dpr), round(height * dpr)
        canvas = QPixmap(pw, ph)
        canvas.setDevicePixelRatio(dpr)
        canvas.fill(Qt.transparent)

        painter = QPainter(canvas)
        painter.setRenderHint(QPainter.Antialiasing)

        shape = QPainterPath()
        shape.addRoundedRect(QRectF(0.5, 0.5, width - 1, height - 1), radius, radius)
        painter.fillPath(shape, self._fallback_color)

        if not self._source.isNull():
            scaled = self._source.scaled(
                QSize(pw, ph), Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation
            )
            sx = (scaled.width() - pw) // 2
            sy = (scaled.height() - ph) // 2
            painter.setClipPath(shape)
            painter.drawPixmap(QRectF(0, 0, width, height), scaled, QRectF(sx, sy, pw, ph))
            painter.setClipping(False)

        painter.setPen(QPen(self._border_color, 1))
        painter.drawPath(shape)
        painter.end()
        return canvas


def _build_dark_palette() -> QPalette:
    """پالت تیره؛ بدون آن، روی تم روشنِ ویندوز متن‌ها مشکی روی زمینه‌ی مشکی می‌شوند."""
    palette = QPalette()
    white = QColor("#ffffff")
    palette.setColor(QPalette.Window, QColor(BASE_COLOR))
    palette.setColor(QPalette.Base, QColor("#101010"))
    palette.setColor(QPalette.AlternateBase, QColor("#181818"))
    palette.setColor(QPalette.Button, QColor("#181818"))
    palette.setColor(QPalette.WindowText, white)
    palette.setColor(QPalette.Text, white)
    palette.setColor(QPalette.ButtonText, white)
    palette.setColor(QPalette.ToolTipBase, QColor("#181818"))
    palette.setColor(QPalette.ToolTipText, white)
    palette.setColor(QPalette.PlaceholderText, QColor("#4a4a4a"))
    palette.setColor(QPalette.Highlight, QColor("#3b6af0"))
    palette.setColor(QPalette.HighlightedText, white)
    palette.setColor(QPalette.Disabled, QPalette.Text, QColor("#7a7a7a"))
    palette.setColor(QPalette.Disabled, QPalette.WindowText, QColor("#7a7a7a"))
    palette.setColor(QPalette.Disabled, QPalette.ButtonText, QColor("#7a7a7a"))
    return palette


def apply_dark_theme(app: QApplication):
    """Fusion + پالت تیره روی کل برنامه.
    پالت باید روی QApplication ست شود: ویجت‌هایی که setStyleSheet دارند (مثل HomePage)
    پالتِ ست‌شده روی پنجره‌ی والد را به ارث نمی‌برند و متنشان مشکی می‌ماند."""
    app.setStyle("Fusion")
    app.setPalette(_build_dark_palette())


class MainWindow(QWidget):
    """پنجره‌ی بدون فریم و شفاف، با سایدبار، نوار عنوان و پشته‌ی صفحه‌ها."""

    def __init__(self, parent=None):
        super().__init__(parent, Qt.Window | Qt.FramelessWindowHint)

        self.setWindowTitle("ویدا")
        self.setWindowIcon(load_icon(BRAND_ICON))
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setMinimumSize(MIN_WINDOW_SIZE)

        self._closing = False
        self._shown_once = False
        self._window_anim: PropertyAnimation | None = None
        self._page_factories: dict[Page, Callable[[], QWidget]] = {}
        self._pages: dict[Page, QWidget] = {}
        self._nav_group = QButtonGroup(self)
        self._nav_group.setExclusive(True)

        self._build_container()
        self._build_navbar()
        self._build_sidebar()
        self._build_page_stack()
        self._build_layouts()
        self._build_resize_grip()

        self._nav_group.idClicked.connect(lambda page_id: self.show_page(Page(page_id)))
        self._register_pages()

        self.resize(BASE_WINDOW_SIZE)
        self.show_page(Page.HOME)
        if animations_enabled():
            self.setWindowOpacity(0.0)  # با اولین نمایش، نرم ظاهر می‌شود

    # ---------- ساخت UI ----------
    def _build_container(self):
        self._container = BackgroundFrame(BG_ICON, WINDOW_RADIUS, BORDER_COLOR, BASE_COLOR)
        self._container.setObjectName("container")
        self._container.setLayoutDirection(Qt.LeftToRight)

    def _build_navbar(self):
        self._navbar = DraggableFrame()
        self._navbar.setObjectName("navbar")
        self._navbar.setFixedHeight(NAVBAR_HEIGHT)
        self._navbar.doubleClicked.connect(self._toggle_maximize)

        # لوگو: برچسبی که ته‌اش تصویر می‌نشیند تا بدون spacer اضافه، پایین‌تر از دکمه‌ها قرار بگیرد
        brand = QLabel()
        brand.setPixmap(self._scaled_pixmap(BRAND_ICON, BRAND_SIZE))
        brand.setAlignment(Qt.AlignLeft | Qt.AlignBottom)
        brand.setFixedSize(BRAND_SIZE.width(), NAVBAR_HEIGHT - 7)
        brand.setAttribute(Qt.WA_TransparentForMouseEvents)  # کشیدن روی لوگو هم پنجره را جابه‌جا کند

        hover_bg = QColor(255, 255, 255, 30)
        self._minimize_button = IconButton(MINIMIZE_ICON, CONTROL_BUTTON_SIZE,
                                           hover_bg=hover_bg, idle_opacity=0.75)
        self._maximize_button = IconButton(MAXIMIZE_ICON, CONTROL_BUTTON_SIZE,
                                           hover_bg=hover_bg, idle_opacity=0.75)
        self._close_button = IconButton(CLOSE_ICON, CONTROL_BUTTON_SIZE,
                                        hover_bg=QColor(232, 17, 35, 235), idle_opacity=0.75)

        self._minimize_button.clicked.connect(self.showMinimized)
        self._maximize_button.clicked.connect(self._toggle_maximize)
        self._close_button.clicked.connect(self.close)

        layout = QHBoxLayout(self._navbar)
        layout.setSpacing(0)
        layout.addWidget(brand, 0, Qt.AlignTop)
        layout.addStretch(1)
        for button in (self._minimize_button, self._maximize_button, self._close_button):

            layout.setContentsMargins(20, 5, 10, 0)
            layout.addWidget(button, 0, Qt.AlignTop)

    def _build_sidebar(self):
        self._sidebar = QWidget()
        self._sidebar.setObjectName("sidebar")
        self._sidebar.setFixedWidth(SIDEBAR_WIDTH)

        layout = QVBoxLayout(self._sidebar)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(NAV_BUTTON_SPACING)
        layout.addSpacing(NAV_TOP_GAP - NAV_BUTTON_SPACING)

        size = QSize(NAV_BUTTON_SIZE, NAV_BUTTON_SIZE)
        for item in NAV_ITEMS:
            button = IconButton(item.icon_path, size, item.checked_icon_path, hover_scale=1.08)
            button.setObjectName(item.object_name)

            self._nav_group.addButton(button, int(item.page))
            layout.addWidget(button, 0, Qt.AlignHCenter)
        layout.addStretch(1)

    def _build_page_stack(self):
        self._page_stack = AnimatedStack()
        self._page_stack.setObjectName("pageStack")
        self._page_stack.setStyleSheet(
            f"#pageStack {{"
            f"  background: transparent;"
            f"  border-top: 1px solid {BORDER_COLOR};"
            f"  border-left: 1px solid {BORDER_COLOR};"
            f"  border-top-left-radius: {PAGE_CORNER_RADIUS}px;"
            f"}}"
        )

    def _build_layouts(self):
        grid = QGridLayout(self._container)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(0)
        grid.addWidget(self._navbar, 0, 0, 1, 2)
        grid.addWidget(self._sidebar, 1, 0)
        grid.addWidget(self._page_stack, 1, 1)
        grid.setColumnStretch(1, 1)
        grid.setRowStretch(1, 1)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.addWidget(self._container)

    def _build_resize_grip(self):
        """گوشه‌ی پایین-راست برای تغییر اندازه (پنجره‌ی بدون فریم این را خودکار ندارد)."""
        self._grip = QSizeGrip(self._container)
        self._grip.setFixedSize(RESIZE_GRIP_SIZE, RESIZE_GRIP_SIZE)
        self._grip.setStyleSheet("QSizeGrip { background: transparent; image: none; }")

    def _scaled_pixmap(self, path: str, size: QSize) -> QPixmap:
        dpr = self.devicePixelRatioF()
        scaled = load_pixmap(path).scaled(
            QSize(round(size.width() * dpr), round(size.height() * dpr)),
            Qt.KeepAspectRatio, Qt.SmoothTransformation,
        )
        scaled.setDevicePixelRatio(dpr)
        return scaled

    # ---------- صفحه‌ها ----------
    def register_page(self, page: Page, factory: Callable[[], QWidget]):
        """کارخانه‌ی صفحه را ثبت می‌کند؛ صفحه در اولین بازدید ساخته می‌شود."""
        self._page_factories[page] = factory

    def show_page(self, page: Page) -> QWidget:
        widget = self._pages.get(page)
        if widget is None:
            factory = self._page_factories.get(page)
            if factory is None:
                raise KeyError(f"No page registered for {page!r}")
            widget = factory()
            self._pages[page] = widget
            self._page_stack.addWidget(widget)
        self._page_stack.setCurrentWidget(widget)

        button = self._nav_group.button(int(page))
        if button is not None:
            button.setChecked(True)
        return widget

    def _register_pages(self):
        self.register_page(Page.HOME, self._create_home_page)
        self.register_page(Page.DOWNLOADS, self._create_download_page)

    def _create_home_page(self) -> QWidget:
        page = HomePage()
        page.submitted.connect(self._on_home_submitted)
        return page

    def _create_download_page(self) -> QWidget:
        page = DownloadPage()
        page.back_requested.connect(lambda: self.show_page(Page.HOME))
        return page

    def _on_home_submitted(self, url: str):
        download_page = self.show_page(Page.DOWNLOADS)
        download_page.load_url(url)

    # ---------- پنجره ----------
    def _toggle_maximize(self):
        if self.isMaximized():
            self.showNormal()
        else:
            self.showMaximized()

    def changeEvent(self, event):
        if event.type() == QEvent.WindowStateChange:
            flat = self.isMaximized() or self.isFullScreen()
            self._container.set_corner_radius(0 if flat else WINDOW_RADIUS)
            self._grip.setVisible(not flat)
        super().changeEvent(event)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        margin = 1
        self._grip.move(self._container.width() - RESIZE_GRIP_SIZE - margin,
                        self._container.height() - RESIZE_GRIP_SIZE - margin)
        self._grip.raise_()

    def _animate_opacity(self, start: float, end: float, duration: int,
                         easing: QEasingCurve.Type, on_finished=None):
        if self._window_anim is not None:
            self._window_anim.stop()
        anim = PropertyAnimation(self, b"windowOpacity", self)
        anim.setDuration(duration)
        anim.setStartValue(start)
        anim.setEndValue(end)
        anim.setEasingCurve(easing)
        if on_finished is not None:
            anim.finished.connect(on_finished)
        self._window_anim = anim
        anim.start()

    def showEvent(self, event):
        super().showEvent(event)
        if not self._shown_once:
            self._shown_once = True
            enable_native_window_animations(self)  # انیمیشن بومیِ minimize/restore در ویندوز
            if animations_enabled():
                self._animate_opacity(0.0, 1.0, 260, QEasingCurve.OutCubic)
            else:
                self.setWindowOpacity(1.0)

    def closeEvent(self, event):
        if not self._closing and animations_enabled() and self.isVisible() and not self.isMinimized():
            # اول محو می‌شود، بعد واقعاً بسته می‌شود
            self._closing = True
            event.ignore()
            self._animate_opacity(self.windowOpacity(), 0.0, 170, QEasingCurve.InCubic, self.close)
            return
        download_page = self._pages.get(Page.DOWNLOADS)
        if download_page is not None:
            download_page.shutdown()
        super().closeEvent(event)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    apply_dark_theme(app)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())
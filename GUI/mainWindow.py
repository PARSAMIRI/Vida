
import sys
from dataclasses import dataclass
from enum import IntEnum
from functools import lru_cache
from typing import Callable

from PySide6.QtCore import QEasingCurve, QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPalette, QPixmap
from PySide6.QtWidgets import (
QApplication,
QButtonGroup,
QGridLayout,
QLabel,
QPushButton,
QVBoxLayout,
QWidget,
)

from qframelesswindow import TitleBar, FramelessWindow


from GUI.pages.download_page import DownloadPage
from GUI.pages.home_page import BASE_WINDOW_SIZE, HomePage
from library.animation.anim import (
AnimatedStack,
Smooth,
animations_enabled,
enable_native_window_animations,
)
from library.animation.engine import PropertyAnimation
from library.paths.paths import abs_path


# ---------------------------------------------------------------------
# تنظیمات
# ---------------------------------------------------------------------

BRAND_ICON = "assets/icons/brand.ico"
WINDOW_BG = "assets/icons/bg.png"

MIN_WINDOW_SIZE = QSize(820, 560)
SIDEBAR_WIDTH = 50
NAV_BUTTON_SIZE = 40
NAV_TOP_GAP = 150
BRAND_SIZE = QSize(29, 29)

FALLBACK_BACKGROUND = "#000000"  # اگر تصویر بارگذاری نشد
TITLE_BAR_BACKGROUND = "#202020"
SIDEBAR_BORDER = "#303030"





@lru_cache(maxsize=None)
def load_pixmap(relative_path: str) -> QPixmap:
    """هر تصویر را فقط یک‌بار از دیسک بارگذاری می‌کند."""
    return QPixmap(abs_path(*relative_path.split("/")))


# ---------------------------------------------------------------------
# تم تاریک
# ---------------------------------------------------------------------

def apply_dark_theme(app: QApplication) -> None:
    palette = QPalette()
    white = QColor("#FFFFFF")

    palette.setColor(QPalette.Window, QColor(FALLBACK_BACKGROUND))
    palette.setColor(QPalette.Base, QColor("#101010"))
    palette.setColor(QPalette.AlternateBase, QColor("#181818"))
    palette.setColor(QPalette.Button, QColor("#181818"))

    palette.setColor(QPalette.WindowText, white)
    palette.setColor(QPalette.Text, white)
    palette.setColor(QPalette.ButtonText, white)
    palette.setColor(QPalette.ToolTipBase, QColor("#181818"))
    palette.setColor(QPalette.ToolTipText, white)
    palette.setColor(QPalette.PlaceholderText, QColor("#777777"))
    palette.setColor(QPalette.Highlight, QColor("#3B6AF0"))
    palette.setColor(QPalette.HighlightedText, white)

    for role in (QPalette.Text, QPalette.WindowText, QPalette.ButtonText):
        palette.setColor(QPalette.Disabled, role, QColor("#7A7A7A"))

    app.setStyle("Fusion")
    app.setPalette(palette)


# ---------------------------------------------------------------------
# نوار عنوان استاندارد کتابخانه
# ---------------------------------------------------------------------

def _title_button_style(hover: str, pressed: str) -> str:
    return f"""
        TitleBarButton {{
            background-color: transparent;
            border: none;
            border-radius: 6px;
        }}
        TitleBarButton:hover {{ background-color: {hover}; }}
        TitleBarButton:pressed {{ background-color: {pressed}; }}
    """


class CustomTitleBar(TitleBar):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.minBtn.clicked.disconnect()
        self.minBtn.clicked.connect(self.window().hide)

        for button in (self.minBtn, self.maxBtn):
            button.setNormalColor(Qt.GlobalColor.darkGray)
            button.setHoverColor(Qt.GlobalColor.white)
            button.setPressedColor(Qt.GlobalColor.white)

        self.closeBtn.setNormalColor(Qt.GlobalColor.white)



# ---------------------------------------------------------------------
# دکمه‌های آیکونی سایدبار
# ---------------------------------------------------------------------

class IconButton(QPushButton):
    """دکمه آیکونی با انیمیشن Hover، Press و تغییر آیکون انتخاب‌شده."""

    def __init__(
        self,
        icon_path: str,
        checked_icon_path: str,
        size: QSize,
        hover_scale: float = 1.08,
        parent=None,
    ):
        super().__init__(parent)

        self._icon = load_pixmap(icon_path)
        self._checked_icon = load_pixmap(checked_icon_path)
        self._hover_scale = hover_scale

        self._hover = Smooth(self, 150)
        self._press = Smooth(self, 90)
        self._checked_t = Smooth(self, 200)

        for animation in (self._hover, self._press, self._checked_t):
            animation.changed.connect(lambda _value: self.update())

        self.setFixedSize(size)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setCheckable(True)
        self.toggled.connect(
            lambda checked: self._checked_t.to(1.0 if checked else 0.0)
        )

    def enterEvent(self, event):
        self._hover.to(1.0)
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hover.to(0.0)
        self._press.to(0.0)
        super().leaveEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._press.to(1.0)
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        self._press.to(0.0)
        super().mouseReleaseEvent(event)

    @staticmethod
    def _draw_pixmap(painter: QPainter, pixmap: QPixmap, opacity: float):
        if opacity <= 0.003 or pixmap.isNull():
            return

        dpr = pixmap.devicePixelRatio()
        width = pixmap.width() / dpr
        height = pixmap.height() / dpr

        painter.setOpacity(opacity)
        painter.drawPixmap(QPointF(-width / 2, -height / 2), pixmap)

    def paintEvent(self, event):
        scale = (
            1.0
            + (self._hover_scale - 1.0) * self._hover.value
            - 0.08 * self._press.value
        )
        checked = self._checked_t.value

        painter = QPainter(self)
        painter.setRenderHints(
            QPainter.RenderHint.Antialiasing
            | QPainter.RenderHint.SmoothPixmapTransform
        )
        painter.translate(self.width() / 2, self.height() / 2)
        painter.scale(scale, scale)

        self._draw_pixmap(painter, self._icon, 1.0 - checked)
        self._draw_pixmap(painter, self._checked_icon, checked)

        painter.end()


# ---------------------------------------------------------------------
# صفحات و ناوبری
# ---------------------------------------------------------------------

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
    NavItem(
        Page.HOME,
        "homeButton",
        "assets/icons/home.png",
        "assets/icons/home_toggled.png",
    ),
    NavItem(
        Page.DOWNLOADS,
        "downloadsButton",
        "assets/icons/downloads.png",
        "assets/icons/downloads_toggled.png",
    ),
)


# ---------------------------------------------------------------------
# پنجره اصلی
# ---------------------------------------------------------------------

class MainWindow(FramelessWindow):
    def __init__(self, parent=None):
        super().__init__(parent=parent)
        self.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        self.setWindowTitle("ویدا")
        self.setWindowIcon(QIcon(load_pixmap(BRAND_ICON)))
        self.setMinimumSize(MIN_WINDOW_SIZE)

        self.setTitleBar(CustomTitleBar(self))

        self._background = load_pixmap(WINDOW_BG)

        self._closing = False
        self._shown_once = False
        self._window_anim: PropertyAnimation | None = None

        self._page_factories: dict[Page, Callable[[], QWidget]] = {}
        self._pages: dict[Page, QWidget] = {}

        self._nav_group = QButtonGroup(self)
        self._nav_group.setExclusive(True)
        self._nav_group.idClicked.connect(
            lambda page_id: self.show_page(Page(page_id))
        )

        # همه ویجت‌ها شفاف‌اند تا تصویر پس‌زمینه در paintEvent دیده شود
        self.setStyleSheet(f"""
            QWidget {{
                background: transparent;
                color: #FFFFFF;
            }}

            TitleBar {{
                background-color: {TITLE_BAR_BACKGROUND};
            }}

            #sidebar {{
                border-right: 1px solid {SIDEBAR_BORDER};
            }}
        """)

        self._build_ui()
        self._register_pages()

        self.resize(BASE_WINDOW_SIZE)
        self.center_window()

        self.show_page(Page.HOME)

        if animations_enabled():
            self.setWindowOpacity(0.0)

        self.titleBar.raise_()

    def center_window(self):
        screen = QApplication.primaryScreen()
        if screen is None:
            return

        screen_geometry = screen.availableGeometry()
        window_geometry = self.frameGeometry()

        window_geometry.moveCenter(screen_geometry.center())
        self.move(window_geometry.topLeft())

    # ---------- پس‌زمینه تصویری ----------

    def paintEvent(self, event):
        painter = QPainter(self)
        target = QRectF(self.rect())

        if self._background.isNull():
            painter.fillRect(self.rect(), QColor(FALLBACK_BACKGROUND))
            painter.end()
            return

        # تصویر با حفظ نسبت، کل پنجره را می‌پوشاند و از مرکز برش می‌خورد
        dpr = self._background.devicePixelRatio()
        pix_w = self._background.width() / dpr
        pix_h = self._background.height() / dpr
        scale = max(target.width() / pix_w, target.height() / pix_h)
        src_w = target.width() / scale
        src_h = target.height() / scale
        source = QRectF(
            (pix_w - src_w) / 2 * dpr,
            (pix_h - src_h) / 2 * dpr,
            src_w * dpr,
            src_h * dpr,
        )

        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.drawPixmap(target, self._background, source)
        painter.end()

    # ---------- ساخت رابط کاربری ----------

    def _build_ui(self):
        content = QWidget(self)
        self._sidebar = self._build_sidebar()
        self._page_stack = AnimatedStack(content)

        content_layout = QGridLayout(content)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(0)
        content_layout.addWidget(self._sidebar, 0, 0)
        content_layout.addWidget(self._page_stack, 0, 1)
        content_layout.setColumnStretch(1, 1)

        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)
        root_layout.addWidget(content)

    def _build_sidebar(self) -> QWidget:
        sidebar = QWidget()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(SIDEBAR_WIDTH)

        brand = QLabel()
        brand.setPixmap(self._scaled_pixmap(BRAND_ICON, BRAND_SIZE))
        brand.setAlignment(Qt.AlignmentFlag.AlignCenter)
        brand.setFixedSize(BRAND_SIZE)

        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(0, 15, 0, 0)
        layout.setSpacing(7)
        layout.addWidget(brand, 0, Qt.AlignmentFlag.AlignHCenter)
        layout.addSpacing(max(0, NAV_TOP_GAP - BRAND_SIZE.height()))

        button_size = QSize(NAV_BUTTON_SIZE, NAV_BUTTON_SIZE)

        for item in NAV_ITEMS:
            button = IconButton(
                item.icon_path, item.checked_icon_path, button_size
            )
            button.setObjectName(item.object_name)
            self._nav_group.addButton(button, int(item.page))
            layout.addWidget(button, 0, Qt.AlignmentFlag.AlignHCenter)

        layout.addStretch(1)
        return sidebar

    def _scaled_pixmap(self, path: str, size: QSize) -> QPixmap:
        dpr = self.devicePixelRatioF()
        pixmap = load_pixmap(path).scaled(
            QSize(round(size.width() * dpr), round(size.height() * dpr)),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        pixmap.setDevicePixelRatio(dpr)
        return pixmap

    # ---------- مدیریت صفحات ----------

    def register_page(self, page: Page, factory: Callable[[], QWidget]):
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

    # ---------- انیمیشن پنجره ----------

    def _animate_opacity(
        self,
        start: float,
        end: float,
        duration: int,
        easing: QEasingCurve.Type,
        on_finished=None,
    ):
        if self._window_anim is not None:
            self._window_anim.stop()

        animation = PropertyAnimation(self, b"windowOpacity", self)
        animation.setDuration(duration)
        animation.setStartValue(start)
        animation.setEndValue(end)
        animation.setEasingCurve(easing)

        if on_finished is not None:
            animation.finished.connect(on_finished)

        self._window_anim = animation
        animation.start()

    def showEvent(self, event):
        super().showEvent(event)

        if self._shown_once:
            return

        self._shown_once = True
        enable_native_window_animations(self)

        if animations_enabled():
            self._animate_opacity(0.0, 1.0, 260, QEasingCurve.Type.OutCubic)
        else:
            self.setWindowOpacity(1.0)

    def closeEvent(self, event):
        if (
            not self._closing
            and animations_enabled()
            and self.isVisible()
            and not self.isMinimized()
        ):
            self._closing = True
            event.ignore()
            self._animate_opacity(
                self.windowOpacity(),
                0.0,
                170,
                QEasingCurve.Type.InCubic,
                self.close,
            )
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
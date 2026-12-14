import sys
import webbrowser
from string import Template

from PySide6.QtCore import Qt, QSize, QTimer, Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from library.animation.anim import GlowFrame, ScaleIconButton, slide_fade_in
from library.paths.paths import abs_path

LOGO_PATH = abs_path("assets", "icons", "banner.png")
SUP_ICON = abs_path("assets", "icons", "sup.png")
SUBMIT_ICON = abs_path("assets", "icons", "submit.png")
SUBMIT_ICON_HOVER = abs_path("assets", "icons", "submit_hover.png")




# ---------- ابعاد پایه (در اندازه BASE_WINDOW_SIZE) ----------
# همه‌ی اندازه‌ها نسبت به این مقادیر با تغییر پنجره مقیاس می‌شوند.
BASE_WINDOW_SIZE = QSize(1073, 650)
MIN_WINDOW_SIZE = QSize(360, 260)
MIN_SCALE = 1.0
MAX_SCALE = 1.0

BASE_LOGO_ICON = QSize(246, 123)
BASE_SUP_ICON = QSize(472, 39)
BASE_SUBMIT_SIZE = 35
BASE_INPUT_FRAME_WIDTH = 524
BASE_INPUT_FRAME_HEIGHT = 52
BASE_INPUT_HEIGHT = 40
BASE_FRAME_MARGINS = (50, 5, 6, 5)  # left, top, right, bottom
BASE_ROOT_MARGIN_X = 40
BASE_ROOT_MARGIN_BOTTOM = 16
BASE_FONT_SIZE = 14
BASE_FRAME_RADIUS = 26

SUPPORTED_LINK = "https://github.com/yt-dlp/yt-dlp/blob/master/supportedsites.md"
STYLE = Template("""
QWidget { font-size: ${font}px; }

/* همه‌ی دکمه‌ها: بدون تغییر رنگ در هاور و کلیک */
QPushButton,
QPushButton:hover,
QPushButton:pressed {
    background: transparent;
    border: none;
}

#inputFrame {
    background: rgba(10, 10, 10, 0.6);
    border: 1px solid #303030;
    border-radius: ${radius}px;
}

#inputBox {
    background: transparent;
    border: none;
    padding: 0 10px;
}
""")


class HoverIconButton(ScaleIconButton):
    """دکمه‌ی ثبت: با هاور، آیکونش نرم به آیکون هاور تبدیل می‌شود و کمی بزرگ می‌شود."""

    def __init__(self, icon_path: str, hover_icon_path: str | None = None,
                 icon_size: QSize | None = None, parent=None):
        super().__init__(icon_path, hover_icon_path, icon_size, hover_scale=1.08, press_scale=0.92,
                         parent=parent)


class HomePage(QWidget):
    submitted = Signal(str)


    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("ویدا")
        self.setLayoutDirection(Qt.RightToLeft)
        self.setMinimumSize(MIN_WINDOW_SIZE)
        self.resize(BASE_WINDOW_SIZE)


        self._style_key = None  # برای جلوگیری از ست‌کردن بی‌مورد استایل
        self._intro_played = False

        self._build_ui()
        self._connect_signals()
        self._apply_scale()

    # ---------- UI ----------
    def _build_ui(self):
        self.logo_button = self._create_logo_button()
        self.input_frame = self._create_input_frame()
        self.sup_button = self._create_sup_button()


        self.root = QVBoxLayout(self)
        self.root.setSpacing(0)
        self.root.addStretch(1)
        self.root.addWidget(self.logo_button, 0, Qt.AlignHCenter)
        self.root.addWidget(self.input_frame, 0, Qt.AlignHCenter)
        self.root.addSpacing(16)
        self.root.addWidget(self.sup_button, 0, Qt.AlignHCenter)
        self.root.addStretch(3)

    def _create_logo_button(self) -> QPushButton:
        button = ScaleIconButton(LOGO_PATH, hover_scale=1.0, press_scale=0.97)
      #  button.setToolTip("صفحه نسخه تازه برنامه")
        button.setObjectName("logoButton")
        return button

    def _create_input_frame(self) -> QFrame:
        frame = GlowFrame()
        frame.setObjectName("inputFrame")

        self.submit_button = HoverIconButton(SUBMIT_ICON, SUBMIT_ICON_HOVER)
        self.submit_button.setObjectName("submitButton")

        self.input_box = QLineEdit()
        self.input_box.setObjectName("inputBox")
        self.input_box.setPlaceholderText("لینک ویدیو یا عکس ...")

        self.input_box.setAlignment(Qt.AlignCenter)
        frame.watch_focus(self.input_box)

        self.frame_layout = QHBoxLayout(frame)
        self.frame_layout.setSpacing(0)

        self.frame_layout.addWidget(self.submit_button)
        self.frame_layout.addWidget(self.input_box)
        return frame

    def _create_sup_button(self) -> QPushButton:
        button = ScaleIconButton(SUP_ICON, hover_scale=1.02, press_scale=0.98)
        button.setToolTip(SUPPORTED_LINK)
        button.setObjectName("supButton")
        return button

    # ---------- ورود نرم ----------
    def showEvent(self, event):
        super().showEvent(event)
        if not self._intro_played:
            self._intro_played = True
            QTimer.singleShot(0, self._play_intro)  # بعد از جاافتادن لی‌اوت

    def _play_intro(self):
        for i, widget in enumerate((self.logo_button, self.input_frame, self.sup_button)):
            slide_fade_in(widget, dy=18, duration=520, delay=80 * i)

    # ---------- Responsive ----------
    def _current_scale(self) -> float:
        sx = self.width() / BASE_WINDOW_SIZE.width()
        sy = self.height() / BASE_WINDOW_SIZE.height()
        return max(MIN_SCALE, min(min(sx, sy), MAX_SCALE))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._apply_scale()

    def _apply_scale(self):
        s = self._current_scale()

        def px(value: float) -> int:
            return max(1, round(value * s))

        def scaled(size: QSize) -> QSize:
            return QSize(px(size.width()), px(size.height()))

        # حاشیه‌های اصلی
        margin_x = px(BASE_ROOT_MARGIN_X)
        self.root.setContentsMargins(margin_x, 0, margin_x, px(BASE_ROOT_MARGIN_BOTTOM))

        # لوگو و دکمه سوپ
        self.logo_button.setIconSize(scaled(BASE_LOGO_ICON))
        self.sup_button.setIconSize(scaled(BASE_SUP_ICON))

        # فریم ورودی (عرض از فضای موجود بیشتر نمی‌شود)
        available_width = max(1, self.width() - 2 * margin_x)
        self.input_frame.setFixedWidth(min(px(BASE_INPUT_FRAME_WIDTH), available_width))
        self.input_frame.setFixedHeight(px(BASE_INPUT_FRAME_HEIGHT))
        self.input_frame.set_radius(px(BASE_FRAME_RADIUS))

        left, top, right, bottom = BASE_FRAME_MARGINS
        self.frame_layout.setContentsMargins(px(left), px(top), px(right), px(bottom))

        # اینپوت و دکمه ثبت
        self.input_box.setFixedHeight(px(BASE_INPUT_HEIGHT))
        submit_size = px(BASE_SUBMIT_SIZE)
        self.submit_button.setFixedSize(submit_size+4, submit_size+4)
        self.submit_button.setIconSize(QSize(submit_size, submit_size))

        # فونت و گردی گوشه‌ها (فقط وقتی تغییر کرد استایل دوباره ست می‌شود)
        style_key = (px(BASE_FONT_SIZE), px(BASE_FRAME_RADIUS))
        if style_key != self._style_key:
            self._style_key = style_key
            self.setStyleSheet(STYLE.substitute(font=style_key[0], radius=style_key[1]))

    # ---------- Signals ----------
    def _connect_signals(self):
        self.submit_button.clicked.connect(self._on_submit)
        self.input_box.returnPressed.connect(self._on_submit)
        self.logo_button.clicked.connect(lambda :webbrowser.open(r"https://github.com/PARSAMIRI/Vida/releases/"))
        self.sup_button.clicked.connect(lambda :webbrowser.open(SUPPORTED_LINK))

    def _on_submit(self):
        text = self.input_box.text().strip()
        if text:
            self.submitted.emit(text)
            self.input_box.clear()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = HomePage()
 #   window.submitted.connect(lambda text: print("submitted:", text))
 #    window.sup_clicked.connect(lambda: print("sup clicked"))
    window.show()
    sys.exit(app.exec())
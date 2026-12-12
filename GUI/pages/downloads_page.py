from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QLabel,
    QProgressBar,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from library.fontChanger.font import set_font

STYLE = """
#titleLabel { font-size: 22px; font-weight: bold; }
#urlLabel { color: #9a9a9a; }
#statusLabel { color: #bdbdbd; }

QProgressBar {
    background: rgba(16, 16, 16, 0.4);
    border: 1px solid #222222;
    border-radius: 8px;
    height: 16px;
    text-align: center;
}
QProgressBar::chunk {
    background: #3b6af0;
    border-radius: 7px;
}

#backButton {
    background: rgba(16, 16, 16, 0.4);
    border: 1px solid #222222;
    border-radius: 18px;
    padding: 8px 28px;
}
"""


class DownloadsPage(QWidget):
    """صفحه دانلود ویدیو؛ لینک را از HomePage می‌گیرد."""

    back_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setLayoutDirection(Qt.RightToLeft)
        self._url = ""

        self.title_label = QLabel("دانلود ویدیو")
        self.title_label.setObjectName("titleLabel")
        self.title_label.setAlignment(Qt.AlignCenter)

        self.url_label = QLabel()
        self.url_label.setObjectName("urlLabel")
        self.url_label.setAlignment(Qt.AlignCenter)
        self.url_label.setLayoutDirection(Qt.LeftToRight)  # لینک چپ‌به‌راست نمایش داده شود
        self.url_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        # لینک‌های بلند باعث بزرگ‌شدن پنجره نشوند
        self.url_label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)

        self.status_label = QLabel("آماده شروع دانلود")
        self.status_label.setObjectName("statusLabel")
        self.status_label.setAlignment(Qt.AlignCenter)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setMaximumWidth(480)

        self.back_button = QPushButton("بازگشت")
        self.back_button.setObjectName("backButton")
        self.back_button.setCursor(Qt.PointingHandCursor)
        self.back_button.clicked.connect(self.back_requested)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(40, 40, 40, 40)
        layout.setSpacing(14)
        layout.addStretch(1)
        layout.addWidget(self.title_label)
        layout.addWidget(self.url_label)
        layout.addSpacing(10)
        layout.addWidget(self.progress_bar, 0, Qt.AlignHCenter)
        layout.addWidget(self.status_label)
        layout.addSpacing(10)
        layout.addWidget(self.back_button, 0, Qt.AlignHCenter)
        layout.addStretch(2)

        self.setStyleSheet(STYLE)

    # ---------- API عمومی ----------
    def start_download(self, url: str):
        """با ورود به صفحه صدا زده می‌شود. منطق واقعی دانلود را اینجا وصل کن."""
        self._url = url
        self.url_label.setText(url)
        self.url_label.setToolTip(url)
        self.set_progress(0)
        self.set_status("در حال آماده‌سازی...")

    def set_progress(self, percent: int):
        self.progress_bar.setValue(max(0, min(100, percent)))

    def set_status(self, text: str):
        self.status_label.setText(text)

    @property
    def url(self) -> str:
        return self._url
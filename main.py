from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import  QApplication
import sys
from  GUI.mainWindow import MainWindow, apply_dark_theme
from library.animation.engine import FrameClock
from library.fontChanger.font import set_font


def main():
    # مقیاس‌های کسری ویندوز (۱۲۵٪، ۱۵۰٪) را گرد نکند تا متن و آیکون‌ها تیز بمانند
    QGuiApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication(sys.argv)
    set_font(app, "Bold")
    FrameClock.instance()  # ساعتِ انیمیشن: هر فریمِ مانیتور (۶۰/۱۲۰/۱۴۴/... هرتز) یک تیک
    apply_dark_theme(app)  # Fusion + پالت تیره؛ روی تم روشنِ ویندوز متن‌ها مشکی نشوند
    win = MainWindow()
    win.show()
    sys.exit(app.exec())

if __name__ == "__main__":
        main()
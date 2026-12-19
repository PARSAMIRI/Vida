from PySide6.QtGui import QIcon, Qt
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon
import sys
from  GUI.mainWindow import MainWindow, apply_dark_theme
from library.animation.engine import FrameClock
from library.fontChanger.font import set_font
from library.paths.paths import abs_path

version = "1.0.1"

def _trayMenu(app, window):
    icon_path = abs_path(
        "assets",
        "icons",
        "logo.png",
    )

    tray_icon = QSystemTrayIcon(QIcon(icon_path), app)
    tray_icon.setToolTip(f"ویدا {version}")

    tray_menu = QMenu()
    tray_menu.setStyleSheet("""
    padding: 10px;
    border:1px solid #303030;
    border-radius: 5px;
    """)
    set_font(tray_menu, "Bold")



    show_action = tray_menu.addAction("نمایش")

    show_action.triggered.connect(window.show)

    quit_action = tray_menu.addAction("خروج")
    quit_action.triggered.connect(app.quit)

    tray_icon.setContextMenu(tray_menu)
    tray_icon.show()


def main():
    # مقیاس‌های کسری ویندوز (۱۲۵٪، ۱۵۰٪) را گرد نکند تا متن و آیکون‌ها تیز بمانند
    #QGuiApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication(sys.argv)
    app.setLayoutDirection(Qt.LayoutDirection.RightToLeft)

    set_font(app, "Bold")
    FrameClock.instance()  # ساعتِ انیمیشن: هر فریمِ مانیتور (۶۰/۱۲۰/۱۴۴/... هرتز) یک تیک
    apply_dark_theme(app)  # Fusion + پالت تیره؛ روی تم روشنِ ویندوز متن‌ها مشکی نشوند
    win = MainWindow()
    win.show()
    _trayMenu(app, win)
    #tray icon
    sys.exit(app.exec())

if __name__ == "__main__":
        main()
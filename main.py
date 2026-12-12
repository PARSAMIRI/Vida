from PySide6.QtWidgets import  QApplication
import sys
from  GUI.mainWindow import MainWindow, apply_dark_theme
from library.fontChanger.font import set_font


def main():
    app = QApplication(sys.argv)
    set_font(app, "Bold")
    apply_dark_theme(app)  # Fusion + پالت تیره؛ روی تم روشنِ ویندوز متن‌ها مشکی نشوند
    win = MainWindow()
    win.show()
    sys.exit(app.exec())

if __name__ == "__main__":
        main()
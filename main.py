"""
Document Desensitizer — entry point.
"""
import sys
import os
import logging
from pathlib import Path

# Make project root importable regardless of where the script is launched from
sys.path.insert(0, str(Path(__file__).resolve().parent))

from PyQt6.QtWidgets import QApplication, QStyleFactory
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont

from ui.main_window import MainWindow

logging.basicConfig(
    level=logging.WARNING,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)


def main():
    # On macOS / high-DPI screens enable proper scaling
    os.environ.setdefault("QT_ENABLE_HIGHDPI_SCALING", "1")

    app = QApplication(sys.argv)
    # Force Fusion style so all QSS rules (especially :checked state colors)
    # render correctly on macOS without native-theme interference.
    app.setStyle(QStyleFactory.create("Fusion"))
    app.setApplicationName("Document Desensitizer")
    app.setApplicationVersion("1.0.0")
    app.setOrganizationName("Desensitizer")

    # Set a clean default font
    font = QFont()
    font.setPointSize(13)
    app.setFont(font)

    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()

"""Ponto de entrada do JARVIS Desktop Command Center."""
import sys

from PySide6.QtWidgets import QApplication

from desktop.controller import JarVisController
from desktop.main_window import MainWindow


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("JARVIS Command Center")
    controller = JarVisController()
    window = MainWindow(controller)
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())

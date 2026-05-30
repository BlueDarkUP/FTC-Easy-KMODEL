#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import sys
import os
import subprocess
import multiprocessing

class DummyStream:
    def write(self, text):
        pass
    def flush(self):
        pass
    def isatty(self):
        return False

if sys.stdout is None:
    sys.stdout = DummyStream()
if sys.stderr is None:
    sys.stderr = DummyStream()

if hasattr(sys, 'frozen'):
    _original_run = subprocess.run
    def _hooked_run(args, **kwargs):
        if args and args[0] == "pip" and "show" in args and "nncase" in args:
            try:
                import nncase
                nncase_path = os.path.dirname(nncase.__file__)
                class MockResult:
                    stdout = f"Location: {nncase_path}\n".encode('utf-8')
                    returncode = 0
                return MockResult()
            except Exception:
                pass
        return _original_run(args, **kwargs)
    subprocess.run = _hooked_run

from PyQt6.QtWidgets import QApplication
from ui.main_window import MainWindow


def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")

    modern_qss = """、
        QMainWindow, QTabWidget > QWidget {
            background-color: #F4F5F7;
        }
        QWidget {
            color: #111111;
            font-family: -apple-system, "Segoe UI", "SF Pro Display", sans-serif;
            font-size: 13px;
        }

        QLabel, QCheckBox, QRadioButton {
            background: transparent;
        }

        QFrame#card {
            background-color: #FFFFFF;
            border: 1px solid #E8E8E8;
            border-radius: 12px;
        }
        QFrame#header {
            background-color: #FFFFFF;
            border: 1px solid #E8E8E8;
            border-radius: 12px;
        }

        QTabWidget::pane {
            border: none;
            background: transparent;
            margin-top: 8px;
        }
        QTabBar::tab {
            background: transparent;
            color: #888888;
            padding: 8px 20px;
            border-bottom: 2px solid transparent;
            font-size: 14px;
            font-weight: 500;
            margin-right: 16px;
        }
        QTabBar::tab:selected {
            color: #111111;
            border-bottom: 2px solid #111111;
            font-weight: 600;
        }
        QTabBar::tab:hover:!selected {
            color: #333333;
        }

        QLineEdit {
            background-color: #F9F9F9;
            border: 1px solid #E0E0E0;
            border-radius: 6px;
            padding: 8px 12px;
            color: #111111;
            selection-background-color: #DDDDDD;
        }

        QComboBox {
            background-color: #F9F9F9;
            border: 1px solid #E0E0E0;
            border-radius: 6px;
            padding: 8px 12px;
            color: #111111;
            selection-background-color: #DDDDDD;
        }
        QComboBox::drop-down { border: none; width: 24px; }
        QComboBox::down-arrow { image: none; border-left: 4px solid transparent; border-right: 4px solid transparent; border-top: 4px solid #888888; margin-right: 8px; }

        QComboBox QAbstractItemView {
            background-color: #FFFFFF;
            border: 1px solid #E8E8E8;
            border-radius: 6px;
            selection-background-color: #F4F5F7;
            selection-color: #111111;
            outline: none;
        }

        QSpinBox, QDoubleSpinBox {
            background-color: #F9F9F9;
            border: 1px solid #E0E0E0;
            border-radius: 6px;
            padding: 8px 12px; 
            color: #111111;
        }
        QSpinBox::up-button, QSpinBox::down-button,
        QDoubleSpinBox::up-button, QDoubleSpinBox::down-button {
            width: 0px;
            height: 0px;
            border: none;
            background: transparent;
        }

        QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {
            border: 1px solid #111111;
            background-color: #FFFFFF;
        }

        QPushButton {
            background-color: #FFFFFF;
            color: #111111;
            border: 1px solid #E0E0E0;
            padding: 8px 16px;
            border-radius: 8px;
            font-weight: 500;
        }
        QPushButton:hover {
            background-color: #F4F5F7;
            border-color: #D0D0D0;
        }
        QPushButton:pressed {
            background-color: #E8E8E8;
        }
        QPushButton:disabled {
            background-color: #F4F5F7;
            color: #BBBBBB;
            border: 1px solid #EEEEEE;
        }

        QPushButton#primaryBtn {
            background-color: #111111;
            color: #FFFFFF;
            border: none;
            border-radius: 10px;
            font-weight: 600;
            font-size: 14px;
            padding: 10px;
        }
        QPushButton#primaryBtn:hover {
            background-color: #333333;
        }
        QPushButton#primaryBtn:disabled {
            background-color: #DDDDDD;
            color: #999999;
        }

        QProgressBar {
            border: none;
            background-color: #E8E8E8;
            border-radius: 4px;
            text-align: center;
            color: transparent;
        }
        QProgressBar::chunk {
            background-color: #111111;
            border-radius: 4px;
        }

        QLabel#capsule {
            background-color: #111111;
            color: #FFFFFF;
            border-radius: 12px;
            padding: 4px 12px;
            font-size: 11px;
            font-weight: bold;
        }
        QLabel#capsule_outline {
            background-color: transparent;
            color: #555555;
            border: 1px solid #DDDDDD;
            border-radius: 12px;
            padding: 4px 12px;
            font-size: 11px;
            font-weight: 600;
        }
        """
    app.setStyleSheet(modern_qss)

    window = MainWindow()
    window.resize(1440, 1100)
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    multiprocessing.freeze_support()
    main()
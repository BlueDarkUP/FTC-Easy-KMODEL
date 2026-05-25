#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import sys
from PyQt6.QtWidgets import QApplication
from ui.main_window import MainWindow


def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")

    # 简单的全局样式，提升现代感
    app.setStyleSheet("""
        QMainWindow {
            background-color: #f5f6fa;
        }
        QGroupBox {
            font-weight: bold;
            border: 1px solid #dcdde1;
            border-radius: 5px;
            margin-top: 10px;
        }
        QGroupBox::title {
            subcontrol-origin: margin;
            subcontrol-position: top left;
            padding: 0 3px;
            left: 10px;
        }
        QPushButton {
            background-color: #00a8ff;
            color: white;
            border: none;
            padding: 8px 16px;
            border-radius: 4px;
            font-weight: bold;
        }
        QPushButton:hover {
            background-color: #0097e6;
        }
        QPushButton:disabled {
            background-color: #7f8fa6;
        }
        QLineEdit, QSpinBox, QComboBox, QDoubleSpinBox {
            padding: 5px;
            border: 1px solid #dcdde1;
            border-radius: 3px;
            background: white;
        }
    """)

    window = MainWindow()
    window.resize(900, 750)
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
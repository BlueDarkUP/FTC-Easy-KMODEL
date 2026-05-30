from PyQt6.QtWidgets import QPushButton, QProgressBar
from PyQt6.QtCore import QPropertyAnimation, QVariantAnimation, QEasingCurve, Qt
from PyQt6.QtGui import QColor


class AnimatedButton(QPushButton):
    """自带悬浮和点击色彩平滑过渡的现代化按钮"""

    def __init__(self, text="", primary=False, parent=None):
        super().__init__(text, parent)
        self.primary = primary
        self._bg_color = QColor("#111111") if primary else QColor("#FFFFFF")
        self._hover_color = QColor("#333333") if primary else QColor("#F4F5F7")
        self._pressed_color = QColor("#000000") if primary else QColor("#E8E8E8")
        self._border_color = QColor("#111111") if primary else QColor("#E0E0E0")
        self._text_color = QColor("#FFFFFF") if primary else QColor("#111111")

        self.setCursor(Qt.CursorShape.PointingHandCursor)

        self._anim = QVariantAnimation(self)
        self._anim.setDuration(250)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.valueChanged.connect(self._update_style)

        self._current_bg = self._bg_color
        self._update_style(self._bg_color)

    def enterEvent(self, event):
        if not self.isEnabled(): return
        self._anim.stop()
        self._anim.setStartValue(self._current_bg)
        self._anim.setEndValue(self._hover_color)
        self._anim.start()
        super().enterEvent(event)

    def leaveEvent(self, event):
        if not self.isEnabled(): return
        self._anim.stop()
        self._anim.setStartValue(self._current_bg)
        self._anim.setEndValue(self._bg_color)
        self._anim.start()
        super().leaveEvent(event)

    def mousePressEvent(self, event):
        if not self.isEnabled(): return
        self._anim.stop()
        self._update_style(self._pressed_color)
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        if not self.isEnabled(): return
        self._update_style(self._hover_color)
        super().mouseReleaseEvent(event)

    def _update_style(self, color):
        self._current_bg = color if isinstance(color, QColor) else QColor(color)
        border = "none" if self.primary else f"1px solid {self._border_color.name()}"
        radius = "10px" if self.primary else "8px"
        font_weight = "600" if self.primary else "500"
        font_size = "14px" if self.primary else "13px"

        self.setStyleSheet(f"""
            QPushButton {{
                background-color: {self._current_bg.name()};
                color: {self._text_color.name()};
                border: {border};
                padding: 10px 16px;
                border-radius: {radius};
                font-weight: {font_weight};
                font-size: {font_size};
            }}
            QPushButton:disabled {{
                background-color: #DDDDDD;
                color: #999999;
                border: none;
            }}
        """)


class SmoothProgressBar(QProgressBar):
    """带数值缓动的进度条"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._anim = QPropertyAnimation(self, b"value")
        self._anim.setDuration(600)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)

        self.setStyleSheet("""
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
        """)

    def setValueSmooth(self, val):
        if val == self.value():
            return
        self._anim.stop()
        self._anim.setStartValue(self.value())
        self._anim.setEndValue(val)
        self._anim.start()

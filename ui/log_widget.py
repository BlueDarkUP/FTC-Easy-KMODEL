from PyQt6.QtWidgets import QTextEdit, QGraphicsOpacityEffect
from PyQt6.QtCore import QPropertyAnimation, QEasingCurve
from PyQt6.QtGui import QFont, QTextCursor


class LogWidget(QTextEdit):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setReadOnly(True)
        self.setFont(QFont("JetBrains Mono", 10))
        if self.fontInfo().family() != "JetBrains Mono":
            self.setFont(QFont("Consolas", 10))

        self.setStyleSheet("""
            QTextEdit {
                background-color: #FFFFFF;
                border: 1px solid #E8E8E8;
                border-radius: 12px;
                padding: 12px;
            }
        """)
        self.setLineWrapMode(QTextEdit.LineWrapMode.NoWrap)

        # 终端启动渐隐过渡
        effect = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(effect)
        self.anim = QPropertyAnimation(effect, b"opacity")
        self.anim.setDuration(800)
        self.anim.setStartValue(0.0)
        self.anim.setEndValue(1.0)
        self.anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.anim.start()

    def append_log(self, text: str, is_error: bool = False, is_success: bool = False):
        self.moveCursor(QTextCursor.MoveOperation.End)

        color = "#555555"
        border_color = "#E8E8E8"
        icon = "•"
        weight = "normal"

        if is_error:
            color = "#111111"
            border_color = "#FF5555"
            icon = "✕"
            weight = "bold"
        elif is_success:
            color = "#111111"
            border_color = "#111111"
            icon = "✓"
            weight = "bold"

        html_text = f"""
        <div style="border-left: 3px solid {border_color}; padding-left: 10px; margin-bottom: 4px; margin-top: 2px;">
            <span style="color: {color}; font-weight: {weight};">{icon}&nbsp;&nbsp;{text}</span>
        </div>
        """

        self.insertHtml(html_text + "<br>")
        self.moveCursor(QTextCursor.MoveOperation.End)

    def clear_log(self):
        self.clear()
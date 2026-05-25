from PyQt6.QtWidgets import QTextEdit
from PyQt6.QtGui import QFont, QTextCursor, QColor
from PyQt6.QtCore import Qt


class LogWidget(QTextEdit):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setReadOnly(True)
        self.setFont(QFont("Consolas", 10))
        self.setStyleSheet("background-color: #2f3640; color: #f5f6fa; padding: 5px;")
        self.setLineWrapMode(QTextEdit.LineWrapMode.NoWrap)

    def append_log(self, text: str, is_error: bool = False, is_success: bool = False):
        """追加日志并自动滚动到底部"""
        self.moveCursor(QTextCursor.MoveOperation.End)

        # 简单的高亮逻辑
        color = "#f5f6fa"  # 默认白偏灰
        if is_error:
            color = "#e84118"  # 红色
        elif is_success:
            color = "#4cd137"  # 绿色
        elif "[警告]" in text:
            color = "#fbc531"  # 黄色
        elif "[转换]" in text or "[打包]" in text:
            color = "#00a8ff"  # 蓝色

        html_text = f'<span style="color: {color};">{text}</span>'
        self.insertHtml(html_text + "<br>")
        self.moveCursor(QTextCursor.MoveOperation.End)

    def clear_log(self):
        self.clear()
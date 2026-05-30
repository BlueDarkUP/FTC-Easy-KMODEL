import pyqtgraph as pg
from PyQt6.QtWidgets import QFrame, QVBoxLayout
from PyQt6.QtCore import Qt


class ChartWidget(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("card")  # 继承主窗口卡片的圆角和边框阴影

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)

        # 全局配置：开启抗锯齿，使用白底黑字适应现代主题
        pg.setConfigOptions(antialias=True)
        pg.setConfigOption('background', '#FFFFFF')
        pg.setConfigOption('foreground', '#555555')

        self.plot_widget = pg.GraphicsLayoutWidget()
        layout.addWidget(self.plot_widget)

        self.history = {}
        self.epochs = []

        self._setup_plots()

    def _create_plot(self, title, row, col):
        p = self.plot_widget.addPlot(row=row, col=col, title=title)
        p.showGrid(x=True, y=True, alpha=0.3)
        p.addLegend(offset=(10, 10))
        # 隐藏边框让UI更清爽
        p.getViewBox().setBorder(None)
        return p

    def _setup_plots(self):
        # 1. Train Loss Plot
        self.p_train = self._create_plot("Train Loss", 0, 0)
        self.curves_train = {
            "box_loss": self.p_train.plot(pen=pg.mkPen('#FF595E', width=2), name="box"),
            "cls_loss": self.p_train.plot(pen=pg.mkPen('#8AC926', width=2), name="cls"),
            "dfl_loss": self.p_train.plot(pen=pg.mkPen('#1982C4', width=2), name="dfl")
        }

        # 2. Val Loss Plot
        self.p_val = self._create_plot("Validation Loss", 1, 0)
        self.curves_val = {
            "val/box_loss": self.p_val.plot(pen=pg.mkPen('#FF595E', width=2, style=Qt.PenStyle.DashLine),
                                            name="val box"),
            "val/cls_loss": self.p_val.plot(pen=pg.mkPen('#8AC926', width=2, style=Qt.PenStyle.DashLine),
                                            name="val cls"),
            "val/dfl_loss": self.p_val.plot(pen=pg.mkPen('#1982C4', width=2, style=Qt.PenStyle.DashLine),
                                            name="val dfl")
        }

        # 3. Metrics Plot
        self.p_metrics = self._create_plot("Metrics (mAP / P / R)", 2, 0)
        self.p_metrics.setYRange(0, 1.05)  # 精度固定在0~1之间
        self.curves_metrics = {
            "metrics/mAP50(B)": self.p_metrics.plot(pen=pg.mkPen('#6A4C93', width=2.5), name="mAP50"),
            "metrics/mAP50-95(B)": self.p_metrics.plot(pen=pg.mkPen('#FFCA3A', width=2.5), name="mAP50-95"),
            "metrics/precision(B)": self.p_metrics.plot(pen=pg.mkPen('#8AC926', width=1.5), name="Precision"),
            "metrics/recall(B)": self.p_metrics.plot(pen=pg.mkPen('#1982C4', width=1.5), name="Recall")
        }

    def update_metrics(self, m: dict):
        epoch = m.get("epoch")
        if epoch is None:
            return

        self.epochs.append(epoch)

        # 保存所有历史记录
        for k, v in m.items():
            if k not in ("epoch", "total"):
                if k not in self.history:
                    self.history[k] = []
                self.history[k].append(v)

        # 更新曲线数据
        for k, curve in self.curves_train.items():
            if k in self.history:
                curve.setData(self.epochs, self.history[k])

        for k, curve in self.curves_val.items():
            if k in self.history:
                curve.setData(self.epochs, self.history[k])

        for k, curve in self.curves_metrics.items():
            if k in self.history:
                curve.setData(self.epochs, self.history[k])

    def clear_charts(self):
        self.epochs.clear()
        self.history.clear()
        all_curves = list(self.curves_train.values()) + list(self.curves_val.values()) + list(
            self.curves_metrics.values())
        for curve in all_curves:
            curve.setData([], [])
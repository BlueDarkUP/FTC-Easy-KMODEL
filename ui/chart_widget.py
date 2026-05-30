import pyqtgraph as pg
from PyQt6.QtWidgets import QFrame, QVBoxLayout
from PyQt6.QtCore import Qt, QTimer


class ChartWidget(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("card")

        # 全局配置，避免由于主题机制导致出现底层黑底现象
        pg.setConfigOptions(antialias=True)
        pg.setConfigOption('background', '#FFFFFF')
        pg.setConfigOption('foreground', '#555555')

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)

        self.plot_widget = pg.GraphicsLayoutWidget()
        self.plot_widget.setBackground('#FFFFFF')
        layout.addWidget(self.plot_widget)

        self.history = {}
        self.epochs = []

        self.crosshairs = []
        self.first_move = True

        self._setup_plots()
        self._setup_crosshair()
        self._setup_line_animation()

    def _create_plot(self, title, row, col):
        p = self.plot_widget.addPlot(row=row, col=col, title=title)
        p.showGrid(x=True, y=True, alpha=0.3)
        p.addLegend(offset=(10, 10))
        p.getViewBox().setBorder(None)
        return p

    def _setup_plots(self):
        self.p_train = self._create_plot("Train Loss", 0, 0)
        self.curves_train = {
            "box_loss": self.p_train.plot(pen=pg.mkPen('#FF595E', width=2), name="box"),
            "cls_loss": self.p_train.plot(pen=pg.mkPen('#8AC926', width=2), name="cls"),
            "dfl_loss": self.p_train.plot(pen=pg.mkPen('#1982C4', width=2), name="dfl")
        }

        self.p_val = self._create_plot("Validation Loss", 1, 0)
        self.p_val.setXLink(self.p_train)
        self.curves_val = {
            "val/box_loss": self.p_val.plot(pen=pg.mkPen('#FF595E', width=2, style=Qt.PenStyle.DashLine), name="val box"),
            "val/cls_loss": self.p_val.plot(pen=pg.mkPen('#8AC926', width=2, style=Qt.PenStyle.DashLine), name="val cls"),
            "val/dfl_loss": self.p_val.plot(pen=pg.mkPen('#1982C4', width=2, style=Qt.PenStyle.DashLine), name="val dfl")
        }

        self.p_metrics = self._create_plot("Metrics (mAP / P / R)", 2, 0)
        self.p_metrics.setYRange(0, 1.05)
        self.p_metrics.setXLink(self.p_train)
        self.curves_metrics = {
            "metrics/mAP50(B)": self.p_metrics.plot(pen=pg.mkPen('#6A4C93', width=2.5), name="mAP50"),
            "metrics/mAP50-95(B)": self.p_metrics.plot(pen=pg.mkPen('#FFCA3A', width=2.5), name="mAP50-95"),
            "metrics/precision(B)": self.p_metrics.plot(pen=pg.mkPen('#8AC926', width=1.5), name="Precision"),
            "metrics/recall(B)": self.p_metrics.plot(pen=pg.mkPen('#1982C4', width=1.5), name="Recall")
        }

        self.plots = [self.p_train, self.p_val, self.p_metrics]

    def _setup_crosshair(self):
        pen = pg.mkPen(color='#BBBBBB', style=Qt.PenStyle.DashLine)
        for p in self.plots:
            vLine = pg.InfiniteLine(angle=90, movable=False, pen=pen)
            hLine = pg.InfiniteLine(angle=0, movable=False, pen=pen)
            p.addItem(vLine, ignoreBounds=True)
            p.addItem(hLine, ignoreBounds=True)

            self.crosshairs.append({
                'plot': p,
                'vLine': vLine,
                'hLine': hLine,
                'tx': 0, 'ty': 0,
                'cx': 0, 'cy': 0
            })

        self.proxy = pg.SignalProxy(self.plot_widget.scene().sigMouseMoved, rateLimit=60, slot=self.mouseMoved)

        self.anim_timer = QTimer(self)
        self.anim_timer.timeout.connect(self._update_crosshair)
        self.anim_timer.start(16)

    def _setup_line_animation(self):
        self.line_anim_timer = QTimer(self)
        self.line_anim_timer.timeout.connect(self._on_line_anim_tick)
        self.line_anim_progress = 1.0

    def mouseMoved(self, evt):
        pos = evt[0]
        if self.plot_widget.sceneRect().contains(pos):
            for ch in self.crosshairs:
                mousePoint = ch['plot'].vb.mapSceneToView(pos)
                ch['tx'] = mousePoint.x()
                ch['ty'] = mousePoint.y()

                if self.first_move:
                    ch['cx'] = ch['tx']
                    ch['cy'] = ch['ty']

            self.first_move = False

    def _update_crosshair(self):
        if not self.first_move:
            for ch in self.crosshairs:
                ch['cx'] += (ch['tx'] - ch['cx']) * 0.15
                ch['cy'] += (ch['ty'] - ch['cy']) * 0.15
                ch['vLine'].setPos(ch['cx'])
                ch['hLine'].setPos(ch['cy'])

    def update_metrics(self, m: dict):
        epoch = m.get("epoch")
        if epoch is None:
            return

        self.epochs.append(epoch)

        for k, v in m.items():
            if k not in ("epoch", "total"):
                if k not in self.history:
                    self.history[k] = []
                self.history[k].append(v)

        if len(self.epochs) > 1:
            self.line_anim_progress = 0.0
            self.line_anim_timer.start(16)
        else:
            self._apply_chart_data(1.0)

    def _on_line_anim_tick(self):
        self.line_anim_progress += 0.04
        if self.line_anim_progress >= 1.0:
            self.line_anim_progress = 1.0
            self.line_anim_timer.stop()

        eased_progress = 1 - pow(1 - self.line_anim_progress, 3)
        self._apply_chart_data(eased_progress)

    def _smooth_and_filter_data(self, x, y, steps=6):
        """
        过滤初始0值并应用 Catmull-Rom 样条插值算法平滑曲线
        """
        # 1. 过滤未初始化产生的 0 异常值
        valid_pairs = [(xi, yi) for xi, yi in zip(x, y) if yi > 0.001]
        if len(valid_pairs) < 3:
            # 如果有效点太少，无法形成曲线，直接返回原始数据
            rx = [p[0] for p in valid_pairs]
            ry = [p[1] for p in valid_pairs]
            return rx, ry

        vx = [p[0] for p in valid_pairs]
        vy = [p[1] for p in valid_pairs]

        # 2. Catmull-Rom 插值算法
        smooth_x = []
        smooth_y = []

        # 在边界外复制点，用于支持边缘插值计算
        px = [vx[0]] + vx + [vx[-1]]
        py = [vy[0]] + vy + [vy[-1]]

        for i in range(1, len(px) - 2):
            x0, x1, x2, x3 = px[i - 1], px[i], px[i + 1], px[i + 2]
            y0, y1, y2, y3 = py[i - 1], py[i], py[i + 1], py[i + 2]

            for step in range(steps):
                t = step / steps
                t2 = t * t
                t3 = t2 * t

                val_x = 0.5 * ((2 * x1) + (-x0 + x2) * t + (2 * x0 - 5 * x1 + 4 * x2 - x3) * t2 + (-x0 + 3 * x1 - 3 * x2 + x3) * t3)
                val_y = 0.5 * ((2 * y1) + (-y0 + y2) * t + (2 * y0 - 5 * y1 + 4 * y2 - y3) * t2 + (-y0 + 3 * y1 - 3 * y2 + y3) * t3)

                smooth_x.append(val_x)
                smooth_y.append(val_y)

        smooth_x.append(vx[-1])
        smooth_y.append(vy[-1])
        return smooth_x, smooth_y

    def _apply_chart_data(self, progress: float):
        all_curve_dicts = [self.curves_train, self.curves_val, self.curves_metrics]

        for curve_dict in all_curve_dicts:
            for k, curve in curve_dict.items():
                if k not in self.history:
                    continue

                y_full = self.history[k]
                x_full = self.epochs

                if len(x_full) < 2 or progress >= 1.0:
                    xs, ys = self._smooth_and_filter_data(x_full, y_full)
                    curve.setData(xs, ys)
                else:
                    x_draw = x_full[:-1]
                    y_draw = y_full[:-1]

                    last_x = x_full[-2]
                    new_x = x_full[-1]
                    curr_x = last_x + (new_x - last_x) * progress

                    last_y = y_full[-2]
                    new_y = y_full[-1]
                    curr_y = last_y + (new_y - last_y) * progress

                    x_draw_anim = x_draw + [curr_x]
                    y_draw_anim = y_draw + [curr_y]

                    # 在呈现之前应用过滤与样条平滑，保证生长的笔触同样是圆润的
                    xs, ys = self._smooth_and_filter_data(x_draw_anim, y_draw_anim)
                    curve.setData(xs, ys)

    def clear_charts(self):
        self.line_anim_timer.stop()
        self.epochs.clear()
        self.history.clear()

        all_curves = list(self.curves_train.values()) + list(self.curves_val.values()) + list(
            self.curves_metrics.values())
        for curve in all_curves:
            curve.setData([], [])
"""
core/trainer.py
YOLO 训练线程，基于 ultralytics
实时通过 Qt 信号推送日志、进度、指标
"""

from __future__ import annotations

import traceback
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from PyQt6.QtCore import QThread, pyqtSignal

from core.dataset import DatasetInfo, TaskType


# ──────────────────────────────────────────────
#  训练配置 dataclass（与 UI 解耦）
# ──────────────────────────────────────────────

@dataclass
class TrainConfig:
    # 数据集
    dataset: DatasetInfo

    # 模型
    backbone: str = "yolov8n"       # yolov8n / yolo11n

    # 基础参数
    epochs: int = 100
    imgsz: int = 320
    batch: int = 16                 # -1 = auto
    device: str = "auto"            # auto / cpu / 0 / 0,1

    # 学习率与优化器
    lr0: float = 0.01
    lrf: float = 0.01
    momentum: float = 0.937
    weight_decay: float = 0.0005
    warmup_epochs: float = 3.0
    warmup_momentum: float = 0.8
    warmup_bias_lr: float = 0.1
    optimizer: str = "auto"         # auto / SGD / Adam / AdamW

    # 正则化
    dropout: float = 0.0
    label_smoothing: float = 0.0

    # 早停
    patience: int = 100

    # 数据加载
    workers: int = 8
    cache: str = "False"            # False / ram / disk
    rect: bool = False

    # 混合精度
    amp: bool = True

    # 数据增强
    hsv_h: float = 0.015
    hsv_s: float = 0.7
    hsv_v: float = 0.4
    degrees: float = 0.0
    translate: float = 0.1
    scale: float = 0.5
    flipud: float = 0.0
    fliplr: float = 0.5
    mosaic: float = 1.0
    mixup: float = 0.0
    copy_paste: float = 0.0

    # 输出
    project: str = "runs"
    name: str = "train"
    save_period: int = -1           # -1 = 只保存 best/last

    # 额外参数（用户自定义 key=value）
    extra: dict = field(default_factory=dict)

    @property
    def model_pt(self) -> str:
        """拼接完整模型文件名，如 yolov8n.pt / yolov8n-cls.pt"""
        suffix = self.dataset.task.yolo_model_suffix
        return f"{self.backbone}{suffix}.pt"

    @property
    def output_dir(self) -> Path:
        return Path(self.project) / self.name

    @property
    def best_pt(self) -> Path:
        return self.output_dir / "weights" / "best.pt"

    def to_ultralytics_kwargs(self) -> dict:
        """转换为 model.train() 的关键字参数"""
        device_val: str | int | list
        if self.device == "auto":
            device_val = ""          # ultralytics 自动选择
        elif "," in self.device:
            device_val = [int(d.strip()) for d in self.device.split(",")]
        elif self.device == "cpu":
            device_val = "cpu"
        else:
            try:
                device_val = int(self.device)
            except ValueError:
                device_val = self.device

        cache_val: bool | str
        if self.cache.lower() == "false":
            cache_val = False
        elif self.cache.lower() in ("true", "ram"):
            cache_val = "ram"
        elif self.cache.lower() == "disk":
            cache_val = "disk"
        else:
            cache_val = False

        kwargs = dict(
            data=str(self.dataset.data_yaml),
            epochs=self.epochs,
            imgsz=self.imgsz,
            batch=self.batch,
            device=device_val,
            lr0=self.lr0,
            lrf=self.lrf,
            momentum=self.momentum,
            weight_decay=self.weight_decay,
            warmup_epochs=self.warmup_epochs,
            warmup_momentum=self.warmup_momentum,
            warmup_bias_lr=self.warmup_bias_lr,
            optimizer=self.optimizer,
            dropout=self.dropout,
            label_smoothing=self.label_smoothing,
            patience=self.patience,
            workers=self.workers,
            cache=cache_val,
            rect=self.rect,
            amp=self.amp,
            hsv_h=self.hsv_h,
            hsv_s=self.hsv_s,
            hsv_v=self.hsv_v,
            degrees=self.degrees,
            translate=self.translate,
            scale=self.scale,
            flipud=self.flipud,
            fliplr=self.fliplr,
            mosaic=self.mosaic,
            mixup=self.mixup,
            copy_paste=self.copy_paste,
            project=self.project,
            name=self.name,
            save_period=self.save_period,
            exist_ok=True,
            verbose=True,
        )
        kwargs.update(self.extra)
        return kwargs


# ──────────────────────────────────────────────
#  训练线程
# ──────────────────────────────────────────────

class TrainThread(QThread):
    # 信号
    log        = pyqtSignal(str)           # 普通日志行
    progress   = pyqtSignal(int, int)      # (当前epoch, 总epoch)
    metrics    = pyqtSignal(dict)          # 每 epoch 结束的指标字典
    finished_ok = pyqtSignal(Path)         # 训练成功，携带 best.pt 路径
    finished_err = pyqtSignal(str)         # 训练失败，携带错误信息

    def __init__(self, config: TrainConfig, parent=None):
        super().__init__(parent)
        self.config = config
        self._stop_requested = False
        self._trainer_ref = None           # 用于外部停止

    # ── 公开方法 ──────────────────────────────
    def request_stop(self):
        """请求停止训练（优雅停止，不强杀线程）"""
        self._stop_requested = True
        if self._trainer_ref is not None:
            # ultralytics Trainer 在下一个 epoch 检查此标志
            self._trainer_ref.stop = True

    # ── 私有回调 ─────────────────────────────
    def _on_train_start(self, trainer):
        self._trainer_ref = trainer
        self.log.emit(f"[训练开始] 模型: {self.config.model_pt}  共 {self.config.epochs} epochs")
        self.log.emit(f"[训练开始] 输出目录: {self.config.output_dir.resolve()}")

    def _on_train_epoch_end(self, trainer):
        epoch = trainer.epoch + 1
        total = trainer.epochs
        self.progress.emit(epoch, total)

        # 收集本 epoch 指标
        loss_names = getattr(trainer, "loss_names", [])
        loss_items = getattr(trainer, "loss_items", [])
        m: dict = {"epoch": epoch, "total": total}

        if loss_items is not None and loss_names:
            for name, val in zip(loss_names, loss_items):
                try:
                    m[name] = float(val)
                except (TypeError, ValueError):
                    pass

        # mAP 等验证指标
        if hasattr(trainer, "metrics") and trainer.metrics:
            for k, v in trainer.metrics.items():
                try:
                    m[k] = float(v)
                except (TypeError, ValueError):
                    pass

        self.metrics.emit(m)

        # 构造简洁日志行
        loss_str = "  ".join(
            f"{k}={v:.4f}" for k, v in m.items()
            if k not in ("epoch", "total") and isinstance(v, float)
        )
        self.log.emit(f"[Epoch {epoch:>4}/{total}]  {loss_str}")

    def _on_train_end(self, trainer):
        self.log.emit("[训练结束] 正在保存最终权重...")

    def _on_val_end(self, validator):
        pass  # 验证指标已在 epoch_end 捕获

    # ── QThread.run ───────────────────────────
    def run(self):
        try:
            # 延迟导入，避免主线程启动变慢
            from ultralytics import YOLO

            self.log.emit(f"[初始化] 加载预训练模型 {self.config.model_pt} ...")
            model = YOLO(self.config.model_pt)

            # 注册回调
            model.add_callback("on_train_start",     self._on_train_start)
            model.add_callback("on_train_epoch_end", self._on_train_epoch_end)
            model.add_callback("on_train_end",       self._on_train_end)

            kwargs = self.config.to_ultralytics_kwargs()
            self.log.emit(f"[初始化] 训练参数: {kwargs}")

            model.train(**kwargs)

            if self._stop_requested:
                self.log.emit("[已停止] 用户手动停止训练")
                self.finished_err.emit("用户手动停止训练")
                return

            best = self.config.best_pt
            if not best.exists():
                # ultralytics 有时把 best.pt 保存在不同地方
                alt = self.config.output_dir / "weights" / "last.pt"
                if alt.exists():
                    best = alt
                    self.log.emit(f"[警告] 未找到 best.pt，使用 last.pt: {best}")
                else:
                    self.finished_err.emit(f"训练完成但找不到权重文件: {self.config.output_dir}")
                    return

            self.log.emit(f"[完成] 最优权重: {best}")
            self.finished_ok.emit(best)

        except ImportError:
            self.finished_err.emit(
                "未安装 ultralytics，请运行：pip install ultralytics"
            )
        except Exception:
            self.finished_err.emit(traceback.format_exc())


# ──────────────────────────────────────────────
#  ONNX 导出（训练后调用）
# ──────────────────────────────────────────────

class ExportThread(QThread):
    log         = pyqtSignal(str)
    finished_ok = pyqtSignal(Path)     # onnx 文件路径
    finished_err = pyqtSignal(str)

    def __init__(self, pt_path: Path, imgsz: int = 320, parent=None):
        super().__init__(parent)
        self.pt_path = pt_path
        self.imgsz   = imgsz

    def run(self):
        try:
            from ultralytics import YOLO
            self.log.emit(f"[导出] 加载权重: {self.pt_path}")
            model = YOLO(str(self.pt_path))
            self.log.emit(f"[导出] 导出为 ONNX (imgsz={self.imgsz}, dynamic=False) ...")
            export_path = model.export(
                format="onnx",
                imgsz=self.imgsz,
                dynamic=False,
                simplify=True,
            )
            onnx_path = Path(str(export_path))
            if not onnx_path.exists():
                self.finished_err.emit(f"导出完成但文件不存在: {onnx_path}")
                return
            self.log.emit(f"[导出完成] {onnx_path}")
            self.finished_ok.emit(onnx_path)
        except ImportError:
            self.finished_err.emit("未安装 ultralytics 或 onnx")
        except Exception:
            self.finished_err.emit(traceback.format_exc())
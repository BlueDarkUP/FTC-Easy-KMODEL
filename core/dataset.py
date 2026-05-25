"""
core/dataset.py
数据集解析、验证、结构推断
支持 YOLO detect / classify / segment 三种格式
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Optional

import yaml


class TaskType(str, Enum):
    DETECT = "detect"
    CLASSIFY = "classify"
    SEGMENT = "segment"

    @property
    def yolo_model_suffix(self) -> str:
        return {"detect": "", "classify": "-cls", "segment": "-seg"}[self.value]

    @property
    def base_model_tag(self) -> str:
        """对应 mindplus/DFRobot 的 base_model 字符串前缀（backbone由调用方拼接）"""
        return {"detect": "det", "classify": "cls", "segment": "seg"}[self.value]


@dataclass
class DatasetInfo:
    root: Path
    task: TaskType
    names: list[str]          # 类别名称列表，按 ID 排序
    train_dir: Path           # 训练集图片目录（绝对路径）
    val_dir: Optional[Path]   # 验证集图片目录（可为 None）
    data_yaml: Path           # data.yaml 路径
    warnings: list[str] = field(default_factory=list)

    @property
    def num_classes(self) -> int:
        return len(self.names)

    def summary(self) -> str:
        lines = [
            f"根目录   : {self.root}",
            f"任务类型 : {self.task.value}",
            f"类别数量 : {self.num_classes}",
            f"类别列表 : {self.names}",
            f"训练集   : {self.train_dir}",
            f"验证集   : {self.val_dir or '无'}",
        ]
        if self.warnings:
            lines.append("警告:")
            for w in self.warnings:
                lines.append(f"  ⚠ {w}")
        return "\n".join(lines)


# ──────────────────────────────────────────────
#  内部工具函数
# ──────────────────────────────────────────────

def _parse_names(raw) -> list[str]:
    """将 data.yaml 中的 names 字段统一转为有序列表"""
    if isinstance(raw, list):
        return [str(n) for n in raw]
    if isinstance(raw, dict):
        return [str(v) for _, v in sorted(raw.items(), key=lambda kv: int(kv[0]))]
    raise ValueError(f"names 字段格式不支持: {type(raw)}")


def _find_existing(*candidates: Path) -> Optional[Path]:
    for p in candidates:
        if p.exists():
            return p
    return None


def _count_images(directory: Path) -> int:
    exts = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}
    if not directory.exists():
        return 0
    return sum(1 for f in directory.rglob("*") if f.suffix.lower() in exts)


# ──────────────────────────────────────────────
#  任务类型推断（不依赖 data.yaml）
# ──────────────────────────────────────────────

def _infer_task_from_structure(root: Path) -> Optional[TaskType]:
    """
    根据目录结构推断任务类型：
    - 有 labels/ 且 labels 下有 .txt  → detect 或 segment
      - segment 判断：任意 .txt 首行第一个数值组数 == 5 以上 → segment
    - 无 labels/，images/ 下直接是子目录（每目录一类）→ classify
    """
    labels_dir = root / "labels"
    images_dir = root / "images"

    # classify 特征：images/train/classA/img.jpg
    if images_dir.exists() and not labels_dir.exists():
        subdirs = [d for d in images_dir.iterdir() if d.is_dir()]
        if subdirs:
            subsubdirs = [d for d in subdirs[0].iterdir() if d.is_dir()]
            if subsubdirs:
                return TaskType.CLASSIFY

    if labels_dir.exists():
        # 取第一个 .txt 判断是 detect 还是 segment
        txt_files = list(labels_dir.rglob("*.txt"))
        if txt_files:
            try:
                with open(txt_files[0]) as f:
                    first_line = f.readline().strip().split()
                # segment: class x1 y1 x2 y2 ... (>5 values)
                if len(first_line) > 5:
                    return TaskType.SEGMENT
                return TaskType.DETECT
            except Exception:
                return TaskType.DETECT
        return TaskType.DETECT

    return None


# ──────────────────────────────────────────────
#  公开 API
# ──────────────────────────────────────────────

class DatasetError(Exception):
    """数据集验证错误，携带用户可读的错误信息"""


def load_dataset(root: str | Path) -> DatasetInfo:
    """
    加载并验证 YOLO 格式数据集，返回 DatasetInfo。
    支持 detect / classify / segment。
    失败时抛出 DatasetError。
    """
    root = Path(root).resolve()
    warnings: list[str] = []

    if not root.exists():
        raise DatasetError(f"数据集路径不存在: {root}")

    # ── 1. 找 data.yaml ──────────────────────────
    data_yaml_path = _find_existing(root / "data.yaml", root / "dataset.yaml")
    if data_yaml_path is None:
        raise DatasetError(
            f"未找到 data.yaml，请确认数据集根目录正确。\n"
            f"当前目录: {root}\n"
            f"目录内容: {[p.name for p in root.iterdir()]}"
        )

    # ── 2. 解析 data.yaml ────────────────────────
    with open(data_yaml_path, encoding="utf-8") as f:
        raw = yaml.safe_load(f) or {}

    names_raw = raw.get("names")
    if not names_raw:
        raise DatasetError("data.yaml 中缺少 names 字段")

    try:
        names = _parse_names(names_raw)
    except ValueError as e:
        raise DatasetError(str(e)) from e

    if not names:
        raise DatasetError("data.yaml 的 names 列表为空")

    # ── 3. 推断任务类型 ──────────────────────────
    # 先尝试从目录结构推断，再尝试从 data.yaml 字段
    task = _infer_task_from_structure(root)
    if task is None:
        # 部分 data.yaml 会有 task 字段（ultralytics 新格式）
        task_str = raw.get("task", "")
        try:
            task = TaskType(task_str)
        except ValueError:
            warnings.append("无法自动推断任务类型，默认使用 detect")
            task = TaskType.DETECT

    # ── 4. 确定训练集路径 ────────────────────────
    train_rel = raw.get("train", "images/train")
    val_rel   = raw.get("val",   "images/val")

    # data.yaml 中 path 字段可以覆盖根目录
    yaml_root = Path(raw["path"]).resolve() if "path" in raw else root

    train_dir = _find_existing(
        yaml_root / train_rel,
        root / train_rel,
        root / "images" / "train",
        root / "train",
    )
    val_dir = _find_existing(
        yaml_root / val_rel,
        root / val_rel,
        root / "images" / "val",
        root / "val",
    )

    if train_dir is None:
        raise DatasetError(
            f"找不到训练集图片目录。\n"
            f"尝试路径: {root / train_rel}\n"
            f"请确认数据集结构正确。"
        )

    # ── 5. 统计图片数量并给出警告 ────────────────
    n_train = _count_images(train_dir)
    if n_train == 0:
        raise DatasetError(f"训练集目录中没有图片: {train_dir}")
    if n_train < 50:
        warnings.append(f"训练集图片较少({n_train}张)，建议每类至少50张以上")

    if val_dir is None:
        warnings.append("未找到验证集目录，训练时将使用部分训练集作为验证")

    # ── 6. classify 专项检查 ─────────────────────
    if task == TaskType.CLASSIFY:
        class_dirs = [d for d in train_dir.iterdir() if d.is_dir()]
        if not class_dirs:
            warnings.append("classify 模式下训练集应为 train/类别名/ 结构")
        elif len(class_dirs) != len(names):
            warnings.append(
                f"train 下子目录数({len(class_dirs)})与 names 类别数({len(names)})不一致"
            )

    return DatasetInfo(
        root=root,
        task=task,
        names=names,
        train_dir=train_dir,
        val_dir=val_dir,
        data_yaml=data_yaml_path,
        warnings=warnings,
    )


def validate_for_huskylens(info: DatasetInfo, imgsz: int = 320) -> list[str]:
    """
    针对 HuskyLens V2 的额外验证，返回警告列表。
    不抛异常，调用方决定是否阻止训练。
    """
    issues: list[str] = []

    if imgsz != 320:
        issues.append(
            f"HuskyLens V2 推荐 imgsz=320，当前设置为 {imgsz}。"
            f"非320尺寸可能导致 kmodel 转换失败或推理异常。"
        )

    if info.num_classes > 80:
        issues.append(f"类别数量({info.num_classes})较多，可能影响推理速度")

    if info.task == TaskType.SEGMENT and info.num_classes > 20:
        issues.append("实例分割模型类别数过多时推理较慢，建议控制在20类以内")

    return issues


def generate_data_yaml_for_classify(info: DatasetInfo) -> str:
    """
    为 classify 任务生成兼容 nncase 转换流程的 data.yaml 内容。
    classify 的 data.yaml names 必须是 dict 格式。
    """
    names_dict = {i: name for i, name in enumerate(info.names)}
    data = {
        "path": str(info.root),
        "train": str(info.train_dir.relative_to(info.root)),
        "val": str(info.val_dir.relative_to(info.root)) if info.val_dir else str(info.train_dir.relative_to(info.root)),
        "nc": info.num_classes,
        "names": names_dict,
    }
    return yaml.dump(data, allow_unicode=True, default_flow_style=False)
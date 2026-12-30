"""脉图 / ArteryLab 轴位 PNG 检测。只加载可信的本地检测权重。"""

import math
import os
import re
from pathlib import Path

LABELS = ("钙化", "脂化", "纤维化")
MODEL_NAMES = ("calcified", "lipid", "fibrous")
CONFIDENCE = 0.25
NMS_IOU = 0.7


def _load_model(weights: Path):
    if weights.suffix.lower() != ".pt" or not weights.is_file():
        raise ValueError("请提供可信的本地 .pt 权重")
    os.environ.setdefault("YOLO_OFFLINE", "true")
    os.environ.setdefault("YOLO_CONFIG_DIR", str(Path(".runtime/ultralytics").resolve()))
    from ultralytics import YOLO

    model = YOLO(str(weights.resolve()))
    if model.task != "detect" or set(model.names) != {0, 1, 2}:
        raise ValueError("需要三类目标检测模型")
    for i, name in model.names.items():
        if name not in (LABELS[i], MODEL_NAMES[i], str(i)):
            raise ValueError("模型类别名称或顺序与三类斑块约定不符")
    return model


def _box(index: int, row: list[float]) -> dict:
    x1, y1, x2, y2, score, cls = row
    if (not all(map(math.isfinite, row)) or cls not in range(len(LABELS))
            or not 0 <= score <= 1):
        raise ValueError("模型返回了无效的类别、置信度或坐标")
    x, y = max(0.0, x1), max(0.0, y1)
    w, h = min(1.0, x2) - x, min(1.0, y2) - y
    if min(w, h) <= 0:
        raise ValueError("模型返回了无效的边界框")
    return dict(slice=index, label=LABELS[int(cls)], confidence=score, x=x, y=y, w=w, h=h)


def predict(folder: Path, weights: Path) -> list[dict]:
    """按数字顺序遍历完整序列。缺片、读片或模型错误向调用方抛出。"""
    from PIL import Image

    paths = sorted(
        (p for p in folder.glob("slice_*.png") if re.fullmatch(r"slice_[0-9]+\.png", p.name)),
        key=lambda p: int(p.stem[6:]),
    )
    if not paths or any(p.name != f"slice_{i}.png" for i, p in enumerate(paths)):
        raise ValueError("轴位切片应从 slice_0.png 起连续编号")
    model = _load_model(weights)
    output = []
    for start in range(0, len(paths), 8):
        images = []
        for path in paths[start:start + 8]:
            with Image.open(path) as source:
                images.append(source.convert("RGB"))
        for i, rows in enumerate(detect(model, images), start):
            output.extend(_box(i, row) for row in rows)
    return output


def detect(model, images):
    """Shared, fixed operating point for inference and slice-level evaluation."""
    results = model.predict(images, imgsz=model.overrides.get("imgsz", 640),
                            conf=CONFIDENCE, iou=NMS_IOU, rect=False, verbose=False, save=False)
    for _, result in zip(images, results, strict=True):
        boxes = result.boxes
        if boxes is None:
            raise ValueError("模型未返回目标检测结果")
        yield [[*xy, score, cls] for xy, score, cls in
               zip(boxes.xyxyn.tolist(), boxes.conf.tolist(), boxes.cls.tolist(), strict=True)]

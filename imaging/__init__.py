"""ArteryLab image pipeline. All results are unvalidated research outputs."""
import json
from pathlib import Path
from typing import Callable

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from PIL.PngImagePlugin import PngInfo

from .geometry import cpr, segment, surface
from .exploratory import METHOD, screen
from .loaders import read_volume
from .phantom import phantom

__all__ = ["process"]


def _window(values, demo):
    # Fixed CTA window: width 900, centre 250.
    pixels = ((np.clip(values, -200., 700.) + 200.) * (255. / 900.)).round().astype("uint8")
    image = Image.fromarray(pixels)
    if demo:
        draw = ImageDraw.Draw(image)
        draw.text((8, 6), "DEMO / SYNTHETIC", fill=255, stroke_width=1, stroke_fill=0,
                  font=ImageFont.load_default(size=12))
    return image


def _flat(values):
    return values.round(4).ravel().tolist()


def process(source: Path | None, output: Path, progress: Callable[[int, str], None]) -> dict:
    """Write into a new/empty result directory. The caller publishes on success."""
    output = Path(output)
    if output.exists() and (not output.is_dir() or output.is_symlink() or any(output.iterdir())):
        raise ValueError("影像输出目录必须为空")
    demo = source is None
    exploratory, total = [], 0
    if demo:
        progress(3, "合成演示 · 生成心脏及冠脉体模")
        volume, field, line, box = phantom()
        mask = field > 0
        boxes, center = [box], box["slice"]
    else:
        progress(3, "读取影像与空间信息")
        volume = read_volume(Path(source))
        progress(20, "启发式分割与中心线提取")
        mask, line = segment(volume)
        field = mask
        boxes, center = [], int(mask.sum(axis=(1, 2)).argmax())
    prefix = "合成演示 · " if demo else ""
    progress(48, prefix + "重建三维表面")
    points, faces = surface(field, volume.affine)
    progress(60, prefix + "沿中心线拉直")
    straightened = cpr(volume, line)
    if not demo:
        progress(67, "密度信号筛查（研究规则，未验证）")
        exploratory, total = screen(volume, mask)
    depth, height, width = volume.data.shape
    output.mkdir(parents=True, exist_ok=True)
    mesh = {"points": _flat(points), "faces": faces.ravel().tolist(), "line": _flat(line)}
    with (output / "mesh.json").open("x", encoding="utf-8") as file:
        json.dump(mesh, file, allow_nan=False, separators=(",", ":"))
    _window(straightened, demo).save(output / "cpr.png")
    for i, plane in enumerate(volume.data):
        if i % max(1, depth // 10) == 0:
            progress(72 + 27 * i // depth, prefix + "保存轴位图像与掩膜")
        info = PngInfo()
        info.add_text("affine_lps_mm", json.dumps(volume.affine.tolist()))
        info.add_text("slice_index", str(i))
        info.add_text("synthetic", str(int(demo)))
        _window(plane, demo).save(output / f"slice_{i}.png", pnginfo=info, compress_level=2)
        Image.fromarray(mask[i].astype("uint8") * 255).save(output / f"mask_{i}.png", pnginfo=info)
    progress(100, prefix + "影像处理完成 · 未评估")
    foreground = int(np.count_nonzero(mask))
    pipeline = dict(source="synthetic" if demo else "dicom" if Path(source).is_dir() else "nifti",
                    segmentation="synthetic" if demo else "heuristic",
                    detection="synthetic" if demo else "exploratory",
                    classification="synthetic" if demo else "density",
                    foreground_voxels=foreground,
                    foreground_mm3=round(foreground * abs(float(np.linalg.det(volume.affine[:3, :3]))), 4),
                    exploratory_total=total, exploratory_truncated=total > len(exploratory),
                    exploratory_method=None if demo else METHOD)
    return dict(width=width, height=height, depth=depth, spacing=volume.spacing.tolist(),
                center=center, boxes=boxes, evaluated=False, model=None,
                pipeline=pipeline, exploratory=exploratory)

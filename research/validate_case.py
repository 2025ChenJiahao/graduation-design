"""Check saved axial mask files against one aligned binary volume, without fitting."""
import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image

from imaging.loaders import read_volume


def compare(folder, label):
    reference = read_volume(label)
    depth, rows, columns = reference.data.shape
    if len(list(folder.glob("mask_*.png"))) != depth:
        raise ValueError("参考影像与输出层数不一致")
    predicted = target = hit = 0
    for z in range(depth):
        with Image.open(folder / f"mask_{z}.png") as img:
            affine = np.array(json.loads(img.info["affine_lps_mm"]))
            if img.info["synthetic"] != "0" or int(img.info["slice_index"]) != z:
                raise ValueError("请使用同一病例的非合成掩膜并核对层号")
            if img.size != (columns, rows) or not np.allclose(affine, reference.affine, atol=1e-4, rtol=0):
                raise ValueError("参考标注与预测空间不匹配")
            m = np.asarray(img) > 0
            gt = reference.data[z] > 0
            predicted += int(m.sum())
            target += int(gt.sum())
            hit += int((m & gt).sum())
    if not target:
        raise ValueError("参考标注为空")
    return dict(depth=depth, predicted=predicted, reference=target, intersection=hit,
                dice=2*hit/(predicted+target), recall=hit/target,
                precision=hit/predicted if predicted else None)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("label", type=Path)
    args = parser.parse_args()
    print(json.dumps(compare(args.folder, args.label), indent=2))

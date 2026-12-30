"""Compare runs with identical split, training budget and operating point."""

import argparse
import csv
import json
import math
from pathlib import Path

from .dataset import DEMO


def compare(paths, out):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    docs = [json.loads(p.read_text(encoding="utf-8")) for p in paths]
    signatures = {
        (d["split"], *(d["run"][key] for key in ("demo", "split_sha256", "seed", "batch",
                                                 "epochs", "torch", "ultralytics")),
         *(d["fixed"][k] for k in ("conf", "nms_iou", "match_iou", "small_area_lt")))
        for d in docs
    }
    if len(signatures) != 1:
        raise ValueError("请仅比较同一划分、训练条件和评估阈值的结果")
    names = [f"{d['run']['variant']} / {d['run']['imgsz']}" for d in docs]
    if len(set(names)) != len(names):
        raise ValueError("重复的模型和分辨率")
    out.mkdir(parents=True, exist_ok=False)
    mode = DEMO if docs[0]["run"]["demo"] else "RESEARCH ONLY"
    rows = [dict(mode=mode, split=d["split"], model=name, params=d["run"]["parameters"],
                 map50=d["map50"], map50_95=d["map50_95"], **d["fixed"])
            for name, d in zip(names, docs)]
    with (out / "comparison.csv").open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)
    fig, axes = plt.subplots(2, 2, figsize=(11, 6.5), layout="constrained")
    fig.suptitle(f"ArteryLab   /   {mode}   /   {docs[0]['split'].upper()}",
                 fontweight="bold", fontsize=15, color="#143A4B")
    fields = (("map50", "mAP @ 0.50"), ("map50_95", "mAP @ 0.50 : 0.95"),
              ("small_recall", f"Small-object recall   (n = {rows[0]['small_gt']})"),
              ("fp_per_slice", "False positives per slice"))
    for ax, (key, title) in zip(axes.flat, fields):
        values = [r[key] for r in rows]
        limit = max([1, *(v for v in values if v is not None)]) if key == "fp_per_slice" else 1
        ax.set_title(title, loc="left", fontsize=11, fontweight="bold")
        ax.set_xlim(0, limit * 1.17)
        ax.set_xticks([limit*i/4 for i in range(5)])
        ax.set_yticks(range(len(rows)), labels=names)
        ax.invert_yaxis()
        ax.set_axisbelow(True)
        ax.grid(axis="x", color="#D8E3E8")
        ax.spines[:].set_visible(False)
        ax.tick_params(length=0, pad=7)
        for i, v in enumerate(values):
            missing = v is None or not math.isfinite(v)
            width = 0 if missing else v
            color = "#166974" if names[i].startswith("baseline") else "#BA552A"
            ax.barh(i, width, height=.44, color=color)
            ax.text(width + .025*limit, i, "N/A" if missing else f"{v:.3f}",
                    va="center", color=color, fontweight="bold")
    fig.savefig(out / "comparison.png", dpi=160)
    plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("metrics", nargs="+", type=Path)
    args = parser.parse_args()
    compare(args.metrics, args.out)

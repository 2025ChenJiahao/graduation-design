"""Local, from-scratch YOLO ablations on one frozen patient split."""

import argparse
import json
import os
from pathlib import Path

from .dataset import DEMO, digest, read_image, verify
from .inference import CONFIDENCE, LABELS, MODEL_NAMES, NMS_IOU, _load_model, detect

SMALL_AREA = (32 / 512) ** 2
ARCH = {"baseline": "yolov8n.yaml", "p2": "yolov8n-p2.yaml"}


def save(path, obj):
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False, allow_nan=False),
                    encoding="utf-8")


def setup(root, out):
    audit = verify(root)
    print(DEMO if audit["demo"] else "RESEARCH ONLY", flush=True)
    out.mkdir(parents=True, exist_ok=False)
    os.environ["YOLO_OFFLINE"] = "true"
    os.environ["YOLO_AUTOINSTALL"] = "false"
    os.environ.setdefault("YOLO_CONFIG_DIR", str(out / "config"))
    os.environ.setdefault("MPLCONFIGDIR", str(out / "mpl"))
    # Generate the YAML from validated local paths only, without executable download keys.
    import yaml
    data = dict(path=root.as_posix(), train="images/train", val="images/val",
                test="images/test", names=list(MODEL_NAMES))
    (out / "dataset.yaml").write_text(yaml.safe_dump(data), encoding="utf-8")
    return audit


def train(args):
    root, out = args.dataset.resolve(), args.run.resolve()
    audit = setup(root, out)
    import torch
    import ultralytics

    model = ultralytics.YOLO(ARCH[args.variant], task="detect")
    spec = dict(demo=audit["demo"], split_sha256=digest(root / "split.json"),
                variant=args.variant, arch=ARCH[args.variant], seed=args.seed,
                imgsz=args.imgsz, epochs=args.epochs, batch=args.batch,
                torch=str(torch.__version__), ultralytics=ultralytics.__version__,
                device=args.device)
    save(out / "run.json", spec)
    model.train(data=str(out / "dataset.yaml"), project=str(out), name="fit",
                epochs=args.epochs, imgsz=args.imgsz, batch=args.batch,
                device=args.device, workers=0, seed=args.seed, deterministic=True,
                pretrained=False, amp=False, optimizer="AdamW", lr0=0.001,
                patience=0, plots=False, save=True, val=True, cache=False,
                mosaic=0, close_mosaic=0, mixup=0, fliplr=0, flipud=0,
                hsv_h=0, hsv_s=0, hsv_v=0, scale=0, translate=0)
    best = out / "fit/weights/best.pt"
    spec.update(weights_sha256=digest(best), parameters=sum(p.numel() for p in model.model.parameters()))
    save(out / "run.json", spec)
    print(best)


def iou(pred, truth):
    left, top, right, bottom = pred[:4]
    _, x, y, w, h = truth
    common = (max(0, min(right, x+w/2) - max(left, x-w/2))
              * max(0, min(bottom, y+h/2) - max(top, y-h/2)))
    return common / ((right-left)*(bottom-top) + w*h - common)


def matched(predictions, truth):
    """Greedy class-aware one-to-one matching within the same slice."""
    hits = set()
    for pred in sorted(predictions, key=lambda row: -row[4]):
        overlap, index = max(((iou(pred, t), i) for i, t in enumerate(truth)
                              if i not in hits and t[0] == pred[5]), default=(0, -1))
        if overlap >= 0.5:
            hits.add(index)
    return hits


def ratio(n, d):
    return n / d if d else None


def fixed_metrics(model, root, records, split):
    selected = [(root / "images" / split / f"{i}.png", r["boxes"])
                for i, r in enumerate(records) if r["split"] == split]
    tp = fp = total = small = small_tp = 0
    for start in range(0, len(selected), 8):
        batch = selected[start:start+8]
        outputs = detect(model, [read_image(path) for path, _ in batch])
        for (_, truth), preds in zip(batch, outputs, strict=True):
            hits = matched(preds, truth)
            tiny = {i for i, b in enumerate(truth) if b[3]*b[4] < SMALL_AREA}
            tp += len(hits)
            fp += len(preds) - len(hits)
            total += len(truth)
            small += len(tiny)
            small_tp += len(hits & tiny)
    return dict(conf=CONFIDENCE, nms_iou=NMS_IOU, match_iou=0.5,
                tp=tp, fp=fp, fn=total-tp, slices=len(selected),
                precision=ratio(tp, tp+fp), recall=ratio(tp, total),
                fp_per_slice=ratio(fp, len(selected)), small_area_lt=SMALL_AREA,
                small_gt=small, small_tp=small_tp, small_recall=ratio(small_tp, small))


def evaluate(args):
    root, run = args.dataset.resolve(), args.run.resolve()
    spec = json.loads((run / "run.json").read_text(encoding="utf-8"))
    weights = run / "fit/weights/best.pt"
    if (spec["split_sha256"] != digest(root / "split.json")
            or digest(weights) != spec.get("weights_sha256")):
        raise ValueError("划分或权重与训练记录不符")
    out = run / ("eval_" + args.split)
    audit = setup(root, out)
    model = _load_model(weights)
    metrics = model.val(data=str(out / "dataset.yaml"), split=args.split, device=args.device,
                        project=str(out), name="ap", batch=spec["batch"], imgsz=spec["imgsz"],
                        workers=0, plots=False, save_json=False, half=False, conf=0.001,
                        iou=NMS_IOU, rect=False)
    per_class = dict.fromkeys(LABELS)
    for i, cls in enumerate(metrics.box.ap_class_index):
        per_class[LABELS[int(cls)]] = dict(ap50=float(metrics.box.ap50[i]),
                                          ap50_95=float(metrics.box.ap[i]))
    report = dict(run=spec, split=args.split, eval_device=args.device,
                  support=audit["summary"][args.split], map50=float(metrics.box.map50),
                  map50_95=float(metrics.box.map), per_class=per_class,
                  fixed=fixed_metrics(model, root, audit["records"], args.split))
    save(out / "metrics.json", report)
    print(json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    fit, score = commands.add_parser("train"), commands.add_parser("evaluate")
    for sub in (fit, score):
        sub.add_argument("dataset", type=Path)
        sub.add_argument("run", type=Path)
        sub.add_argument("--device", default="cpu")
    fit.add_argument("--variant", choices=ARCH, default="baseline")
    fit.add_argument("--epochs", type=int, default=100)
    fit.add_argument("--imgsz", type=int, default=512)
    fit.add_argument("--batch", type=int, default=4)
    fit.add_argument("--seed", type=int, default=42)
    score.add_argument("--split", choices=("val", "test"), default="val")
    args = parser.parse_args()
    if args.command == "train":
        if args.imgsz < 64 or args.imgsz % 32 or min(args.epochs, args.batch) < 1:
            parser.error("imgsz 应为不小于 64 的 32 倍数，epochs 和 batch 均须为正")
        train(args)
    else:
        evaluate(args)

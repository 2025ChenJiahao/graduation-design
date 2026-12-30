"""Validate a de-identified manifest and freeze a patient-level split."""

import argparse
import csv
import hashlib
import json
import math
import random
import re
from collections import Counter
from pathlib import Path

from PIL import Image, ImageDraw

from .inference import LABELS

FIELDS = ("patient_id", "study_id", "slice", "image", "label")
SPLITS = ("train", "val", "test")
DEMO = "SYNTHETIC DEMO / NON-CLINICAL"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_boxes(path):
    boxes = []
    for n, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        if not line.strip():
            continue
        try:
            label, *values = line.split()
            x, y, w, h = map(float, values)
            if (label not in ("0", "1", "2") or not 0 < w <= 1 or not 0 < h <= 1
                    or not w/2 <= x <= 1-w/2 or not h/2 <= y <= 1-h/2):
                raise ValueError
            box = (int(label), x, y, w, h)
            if box in boxes:
                raise ValueError
        except ValueError as exc:
            raise ValueError(f"{path}:{n} 无效或重复的 YOLO 框") from exc
        boxes.append(box)
    return boxes


def read_image(path):
    with Image.open(path) as im:
        if im.format != "PNG" or im.mode not in ("L", "RGB") or im.n_frames != 1:
            raise ValueError(f"{path} 需要单帧灰度或 RGB PNG")
        return im.convert("RGB")


def validate(manifest):
    base = manifest.resolve().parent
    records, studies, pixels = [], {}, {}
    keys, files = set(), set()
    with manifest.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != list(FIELDS):
            raise ValueError(f"表头应为 {','.join(FIELDS)}")
        for n, row in enumerate(reader, 2):
            if None in row or not all(v and v.strip() for v in row.values()):
                raise ValueError(f"第 {n} 行缺字段或有多余字段")
            patient, study, index, image, label = (row[k].strip() for k in FIELDS)
            patient, study = patient.casefold(), study.casefold()
            if studies.setdefault(study, patient) != patient:
                raise ValueError(f"第 {n} 行检查编号跨患者复用")
            if not re.fullmatch(r"0|[1-9][0-9]*", index) or (study, index) in keys:
                raise ValueError(f"第 {n} 行切片编号无效或重复")
            keys.add((study, index))
            img, txt = ((base / x).resolve(strict=True) for x in (image, label))
            for path, suffix in ((img, ".png"), (txt, ".txt")):
                if (not path.is_relative_to(base) or not path.is_file()
                        or path.suffix.lower() != suffix or path in files):
                    raise ValueError(f"第 {n} 行路径越界、格式错误或重复使用文件")
                files.add(path)
            im = read_image(img)
            pixel_hash = hashlib.sha256(im.tobytes()).hexdigest()
            if pixels.setdefault((im.size, pixel_hash), patient) != patient:
                raise ValueError(f"第 {n} 行不同患者存在相同像素，需核对来源")
            records.append(dict(patient=patient, study=study, index=int(index),
                                img=img, pixels=pixel_hash, boxes=read_boxes(txt)))
    if not records:
        raise ValueError("空清单")
    return sorted(records, key=lambda r: (r["patient"], r["study"], r["index"]))


def partition(records, seed):
    patients = sorted({r["patient"] for r in records})
    count = len(patients)
    if count < 3:
        raise ValueError("至少需要三名患者")
    # Hold out whole patients. Never select a seed based on evaluation scores.
    random.Random(seed).shuffle(patients)
    hold = max(1, round(count * 0.15))
    groups = [patients[2*hold:], patients[:hold], patients[hold:2*hold]]
    return {p: split for split, group in zip(SPLITS, groups) for p in group}


def summary(records):
    result = {}
    for split in SPLITS:
        rows = [r for r in records if r["split"] == split]
        counts = Counter(b[0] for r in rows for b in r["boxes"])
        if not counts:
            raise ValueError(f"{split} 无阳性框，无法评价")
        if split == "train" and len(counts) != len(LABELS):
            raise ValueError("训练集未覆盖全部三类")
        result[split] = dict(patients=len({r["patient"] for r in rows}),
                             slices=len(rows), negatives=sum(not r["boxes"] for r in rows),
                             boxes={name: counts[i] for i, name in enumerate(LABELS)})
    return result


def prepare(manifest, out, seed=42, demo=False):
    records = validate(manifest)
    assignment = partition(records, seed)
    for r in records:
        r["split"] = assignment[r["patient"]]
    stats = summary(records)
    out.mkdir(parents=True, exist_ok=False)
    for split in SPLITS:
        for kind in ("images", "labels"):
            (out / kind / split).mkdir(parents=True)
    for i, r in enumerate(records):
        split = r["split"]
        img = out / "images" / split / f"{i}.png"
        txt = out / "labels" / split / f"{i}.txt"
        im = read_image(r.pop("img"))
        if hashlib.sha256(im.tobytes()).hexdigest() != r["pixels"]:
            raise ValueError("清单图像在处理期间发生变化")
        im.save(img)
        txt.write_text("".join(" ".join(map(str, box)) + "\n" for box in r["boxes"]),
                       encoding="utf-8")
        r.update(image_sha256=digest(img), label_sha256=digest(txt))
    audit = dict(demo=demo, seed=seed, labels=LABELS, summary=stats, records=records)
    (out / "split.json").write_text(json.dumps(audit, ensure_ascii=False, indent=2),
                                    encoding="utf-8")
    print(DEMO if demo else "RESEARCH", json.dumps(stats, ensure_ascii=False))


def verify(root):
    """Check frozen contents before training or evaluating, including extra files."""
    audit = json.loads((root / "split.json").read_text(encoding="utf-8"))
    records = audit["records"]
    if tuple(audit["labels"]) != LABELS or summary(records) != audit["summary"]:
        raise ValueError("划分统计或类别不符")
    mapping = partition(records, audit["seed"])
    expected, studies, pixels = set(), {}, {}
    for i, r in enumerate(records):
        split, patient = r["split"], r["patient"]
        if (mapping[patient] != split or studies.setdefault(r["study"], patient) != patient
                or pixels.setdefault(r["pixels"], patient) != patient):
            raise ValueError("患者划分不符或存在泄漏")
        for kind, suffix in (("image", "png"), ("label", "txt")):
            path = root / (kind + "s") / split / f"{i}.{suffix}"
            if not path.is_file() or digest(path) != r[kind + "_sha256"]:
                raise ValueError(f"划分后文件已变化 {path}")
            expected.add(path)
    actual = {p for d in ("images", "labels") for s in SPLITS
              for p in (root / d / s).rglob("*") if p.is_file()}
    if actual != expected:
        raise ValueError("划分目录存在清单外文件")
    return audit


def synthetic(out, seed):
    """Geometric fixtures only. No clinical images or findings."""
    out.mkdir(parents=True, exist_ok=False)
    rng = random.Random(seed)
    with (out / "manifest.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(FIELDS)
        for i in range(10):
            folder = out / f"demo{i}"
            folder.mkdir()
            for j in range(3):
                image = folder / f"slice_{j}.png"
                txt = image.with_suffix(".txt")
                im = Image.new("L", (128, 128), 15)
                draw = ImageDraw.Draw(im)
                draw.text((2, 1), f"DEMO {i}-{j} NONCLINICAL", fill=145, font_size=9)
                boxes = []
                if j != 2:
                    for c, size in enumerate((7, 10, 14)):
                        x, y = 8 + c*40 + rng.randrange(14), rng.randrange(20, 107)
                        draw.ellipse((x, y, x+size-1, y+size-1), fill=240-c*60)
                        boxes.append(f"{c} {(x+size/2)/128} {(y+size/2)/128} {size/128} {size/128}\n")
                im.save(image)
                txt.write_text("".join(boxes), encoding="utf-8")
                writer.writerow((folder.name, f"study{i}", j, image.relative_to(out),
                                 txt.relative_to(out)))
    prepare(out / "manifest.csv", out / "frozen", seed, demo=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    check = commands.add_parser("check")
    check.add_argument("manifest", type=Path)
    freeze = commands.add_parser("prepare")
    freeze.add_argument("manifest", type=Path)
    for sub in (freeze, commands.add_parser("demo")):
        sub.add_argument("out", type=Path)
        sub.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    if args.command == "check":
        print(f"通过校验 {len(validate(args.manifest))} 张")
    elif args.command == "prepare":
        prepare(args.manifest, args.out, args.seed)
    else:
        synthetic(args.out, args.seed)

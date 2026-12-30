"""Unit checks run without trained weights or any network access."""

import csv
from types import SimpleNamespace

import pytest
from PIL import Image

from research import dataset, experiment, inference


@pytest.fixture
def demo(tmp_path):
    folder = tmp_path / "demo"
    dataset.synthetic(folder, 42)
    return folder


def test_freeze_deterministic_and_disjoint(demo):
    frozen = demo / "frozen"
    audit = dataset.verify(frozen)
    assert audit["demo"]
    groups = [{r["patient"] for r in audit["records"] if r["split"] == s}
              for s in dataset.SPLITS]
    assert [len(g) for g in groups] == [6, 2, 2]
    assert len(set.union(*groups)) == 10
    manifest = demo / "manifest.csv"
    header, *body = manifest.read_text().splitlines()
    manifest.write_text("\n".join([header, *reversed(body)]))
    dataset.prepare(manifest, demo / "copy", demo=True)
    assert (frozen / "split.json").read_bytes() == (demo / "copy/split.json").read_bytes()


def test_tamper_and_extra_images(demo):
    root = demo / "frozen"
    next(root.glob("labels/*/*.txt")).write_text("bad")
    with pytest.raises(ValueError, match="变化"):
        dataset.verify(root)


def test_extra_image(demo):
    root = demo / "frozen"
    (root / "images/train/new.png").write_bytes(b"")
    with pytest.raises(ValueError, match="清单外"):
        dataset.verify(root)


def test_pixel_leak(demo):
    src, dst = [demo / f"demo{i}/slice_0.png" for i in (0, 1)]
    with Image.open(src) as image:
        image.convert("RGB").save(dst)
    with pytest.raises(ValueError, match="相同像素"):
        dataset.validate(demo / "manifest.csv")


def test_study_leak(demo):
    path = demo / "manifest.csv"
    with path.open() as file:
        rows = list(csv.reader(file))
    rows[1][1] = rows[-1][1]
    with path.open("w", newline="") as file:
        csv.writer(file).writerows(rows)
    with pytest.raises(ValueError, match="检查编号"):
        dataset.validate(path)


@pytest.mark.parametrize("line", ["3 .5 .5 .2 .2", "0 .5 nan .1 .1", "1 .5 .5 inf .3",
                                  "0 .1 .1 .3 .2", "0 .1 .1 0 .1", "1 .1 .1 .2",
                                  "2 .5 .5 .1 .1\n2 .5 .5 .1 .1"])
def test_invalid_label(tmp_path, line):
    path = tmp_path / "label.txt"
    path.write_text(line)
    with pytest.raises(ValueError, match="YOLO"):
        dataset.read_boxes(path)


def test_missing_slice_or_weights(tmp_path):
    Image.new("L", (32, 32)).save(tmp_path / "slice_1.png")
    with pytest.raises(ValueError, match="连续"):
        inference.predict(tmp_path, tmp_path / "missing.pt")
    Image.new("L", (32, 32)).save(tmp_path / "slice_0.png")
    with pytest.raises(ValueError, match="权重"):
        inference.predict(tmp_path, tmp_path / "missing.pt")


def test_numeric_order_and_contract(tmp_path, monkeypatch):
    for i in range(12):
        Image.new("L", (32, 32), i).save(tmp_path / f"slice_{i}.png")

    def fake_predict(images, **kw):
        assert kw["conf"] == 0.25
        for im in images:
            cls = im.getpixel((0, 0))[0] % 3
            boxes = SimpleNamespace(xyxyn=SimpleNamespace(tolist=lambda: [[.125, .25, .5, .75]]),
                                    cls=SimpleNamespace(tolist=lambda: [cls]),
                                    conf=SimpleNamespace(tolist=lambda: [.9]))
            yield SimpleNamespace(boxes=boxes)

    model = SimpleNamespace(overrides={}, predict=fake_predict)
    monkeypatch.setattr(inference, "_load_model", lambda _: model)
    boxes = inference.predict(tmp_path, tmp_path / "fake.pt")
    assert boxes == [dict(slice=i, label=inference.LABELS[i % 3], confidence=.9,
                          x=.125, y=.25, w=.375, h=.5) for i in range(12)]


def test_matching_and_empty_denominator():
    truth = [(1, .5, .5, .5, .5), (2, .5, .5, .5, .5)]
    pred = [.25, .25, .75, .75, .8, 1]
    assert experiment.matched([pred, pred], truth) == {0}
    assert experiment.matched([pred], []) == set()
    assert experiment.ratio(0, 0) is None

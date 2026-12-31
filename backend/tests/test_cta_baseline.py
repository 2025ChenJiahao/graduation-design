"""Actual CTA file -> volume -> segmentation -> rule signals or 3-class inference."""
import io
import hashlib
from pathlib import Path

import nibabel as nib
import numpy as np
import pytest
from PIL import Image
from pydicom import FileDataset, FileMetaDataset
from pydicom.uid import CTImageStorage, ExplicitVRLittleEndian, generate_uid

from backend import processing
from backend.schemas import Meta
from backend.tests.test_api import client, workspace, login, ok, run, upload


def signal_tube():
    z, y, x = np.indices((40, 64, 64))
    mask = ((x - 31)**2 + (y - 30)**2 < 4.5**2) & (z > 1) & (z < 38)
    data = np.where(mask, 380, -100).astype("<i2")
    data[8:11, 29:32, 30:33] = 900
    data[17:20, 29:32, 30:33] = 210
    data[28:31, 29:32, 30:33] = 80
    return data


def signal_dicom(data):
    series, reference = generate_uid(), generate_uid()
    files = []
    for z, pixels in enumerate(data):
        meta = FileMetaDataset()
        meta.TransferSyntaxUID = ExplicitVRLittleEndian
        meta.MediaStorageSOPClassUID = CTImageStorage
        meta.MediaStorageSOPInstanceUID = generate_uid()
        ds = FileDataset(None, {}, file_meta=meta, preamble=bytes(128))
        ds.SeriesInstanceUID, ds.FrameOfReferenceUID = series, reference
        ds.Modality = "CT"
        ds.Rows, ds.Columns = pixels.shape
        ds.ImagePositionPatient = [0., 0., z*1.2]
        ds.ImageOrientationPatient = [1., 0., 0., 0., 1., 0.]
        ds.PixelSpacing = [.7, .7]
        ds.BitsAllocated = ds.BitsStored = 16
        ds.HighBit = 15
        ds.SamplesPerPixel = ds.PixelRepresentation = 1
        ds.PhotometricInterpretation = "MONOCHROME2"
        ds.RescaleSlope, ds.RescaleIntercept = 2, -1024
        ds.PixelData = ((pixels + 1024)//2).astype("<i2").tobytes()
        f = io.BytesIO()
        ds.save_as(f, enforce_file_format=True)
        files.append(("files", (f"layer-{z}.dcm", f.getvalue())))
    return files[::-1]


def uploaded_hashes(folder):
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in (folder.iterdir() if folder.is_dir() else (folder,))}


@pytest.mark.parametrize("source", ["dicom", "nifti"])
def test_actual_untrained_flow_keeps_intensities_and_labels_safe(client, workspace, source):
    data = signal_tube()
    h = login(client)
    files = signal_dicom(data) if source == "dicom" else [
        ("files", ("synthetic.nii", nib.Nifti1Image(
            data.transpose(2, 1, 0), np.diag([-.7, -.7, 1.2, 1.])).to_bytes()))]
    path = upload(client, h, files=files)
    case_id = path.split("/")[-1]
    source_path = workspace / "images" / case_id / ("dicom" if source == "dicom" else "input.nii")
    original = uploaded_hashes(source_path)
    result = run(client, h, path)
    assert result["status"] == "done", result
    meta = result["meta"]
    assert not meta["evaluated"] and meta["boxes"] == [] and meta["model"] is None
    assert meta["pipeline"]["source"] == source
    assert meta["pipeline"]["detection"] == "exploratory"
    assert meta["pipeline"]["classification"] == "density"
    assert meta["pipeline"]["foreground_voxels"] > 0
    assert meta["pipeline"]["foreground_mm3"] > 0
    assert meta["pipeline"]["exploratory_total"] >= len(meta["exploratory"]) > 0
    assert any(b["label"] == "高密度信号" and 8 <= b["slice"] <= 10
               for b in meta["exploratory"])
    assert all("confidence" not in b and b["start_slice"] == b["slice"] == b["end_slice"]
               for b in meta["exploratory"])
    assert {"中密度信号", "低密度信号"} <= {b["label"] for b in meta["exploratory"]}
    # DICOM input has raw stored values; verified HU reassembly and exact fixed
    # window pixels. No overlay or candidate mark burned into patient image.
    expected = ((np.clip(data[8].astype(np.float32), -200., 700.) + 200.) *
                (255./900.)).round().astype("uint8")
    img = client.get(path + "/files/slice_8.png", headers=h)
    assert img.status_code == 200
    with Image.open(io.BytesIO(img.content)) as actual:
        np.testing.assert_array_equal(np.asarray(actual), expected)
    assert uploaded_hashes(source_path) == original


def test_real_three_class_adapter_path_not_mixed_with_rule_signals(client, workspace, monkeypatch):
    from backend.tests.test_api import admin
    h = login(client)
    weights = workspace/"weights"/"adapter-fixture.pt"
    weights.write_bytes(b"fixture")
    ok(client.post("admin/models", headers=admin(client), json={"name": weights.name}))
    data = signal_tube()
    path = upload(client, h, [("files", ("synthetic.nii", nib.Nifti1Image(
        data.transpose(2, 1, 0), np.diag([-.7, -.7, 1.2, 1.])).to_bytes()))])
    # Deliberately mocked adapter output verifies routing and category handling;
    # does not assert anything about real model inference accuracy.
    boxes = [dict(slice=s, label=l, confidence=.6, x=.25, y=.3, w=.1, h=.1)
             for s, l in zip((8, 17, 28), ("钙化", "脂化", "纤维化"), strict=True)]
    def infer(folder, selected):
        assert selected == weights and len(list(folder.glob("slice_*.png"))) == 40
        return boxes
    monkeypatch.setattr(processing, "predict", infer)
    result = run(client, h, path)
    assert result["status"] == "done", result
    meta = result["meta"]
    assert meta["model"] == weights.name and meta["evaluated"]
    assert meta["pipeline"]["detection"] == meta["pipeline"]["classification"] == "yolo"
    assert meta["exploratory"] == [] and meta["pipeline"]["exploratory_total"] == 0
    assert meta["boxes"] == boxes
    Meta.model_validate(meta)


def test_real_offline_yolo_loader_and_inference_on_tiny_untrained_checkpoint(tmp_path, monkeypatch):
    """Smoke test the actual framework, but never install or use a clinical weight."""
    from research.inference import predict

    monkeypatch.setenv("YOLO_OFFLINE", "true")
    monkeypatch.setenv("YOLO_CONFIG_DIR", str(tmp_path / "settings"))
    YOLO = pytest.importorskip("ultralytics").YOLO
    config = tmp_path / "toy-untrained.yaml"
    # Fresh tiny randomly initialized model; no downloaded checkpoint or training.
    config.write_text("""nc: 3
backbone:
  - [-1, 1, Conv, [8, 3, 2]]
  - [-1, 1, Conv, [16, 3, 2]]
  - [-1, 1, Conv, [24, 3, 2]]
head:
  - [[0, 1, 2], 1, Detect, [nc]]
""", encoding="utf-8")
    model = YOLO(str(config), task="detect", verbose=False)
    model.model.names = {0: "calcified", 1: "lipid", 2: "fibrous"}
    model.model.args["imgsz"] = 64
    model.overrides["imgsz"] = 64
    weights = tmp_path / "untrained-test-fixture.pt"
    model.save(weights)
    images = tmp_path / "synthetic-slices"
    images.mkdir()
    for i, pixels in enumerate(signal_tube()[:2]):
        pixels = ((np.clip(pixels.astype(np.float32), -200., 700.) + 200.) *
                  (255./900.)).round().astype("uint8")
        Image.fromarray(pixels).save(images / f"slice_{i}.png")
    output = predict(images, weights)
    assert isinstance(output, list)
    assert all(x["slice"] in (0, 1) and x["label"] in ("钙化", "脂化", "纤维化")
               for x in output)
    # The random checkpoint is only a temporary API/framework smoke fixture;
    # empty or nonempty predictions say nothing about plaque or accuracy.

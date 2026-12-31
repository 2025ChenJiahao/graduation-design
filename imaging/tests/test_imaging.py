import json

import nibabel as nib
import numpy as np
import pydicom
import pytest
from PIL import Image
from pydicom.uid import CTImageStorage, ExplicitVRLittleEndian, generate_uid
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

from imaging import process
from imaging.loaders import read_volume
from research.validate_case import compare


def run(source, out):
    events = []
    meta = process(source, out, lambda p, s: events.append((p, s)))
    assert json.loads(json.dumps(meta, allow_nan=False)) == meta
    assert set(meta) == set("width height depth spacing center boxes evaluated model pipeline exploratory".split())
    assert meta["evaluated"] is False and meta["model"] is None
    pipeline = meta["pipeline"]
    assert pipeline["source"] == ("synthetic" if source is None else
                                  "dicom" if source.is_dir() else "nifti")
    assert pipeline["foreground_voxels"] > 0 and pipeline["foreground_mm3"] > 0
    assert pipeline["detection"] == ("synthetic" if source is None else "exploratory")
    assert pipeline["classification"] == ("synthetic" if source is None else "density")
    assert pipeline["exploratory_total"] >= len(meta["exploratory"])
    assert all("confidence" not in b for b in meta["exploratory"])
    assert 0 <= meta["center"] < meta["depth"]
    assert events[-1][0] == 100
    assert all(isinstance(p, int) and 0 <= p <= 100 and s for p, s in events)
    assert [p for p, _ in events] == sorted(p for p, _ in events)
    for i in range(meta["depth"]):
        for kind in ["mask", "slice"]:
            with Image.open(out / f"{kind}_{i}.png") as im:
                assert im.mode == "L" and im.size == (meta["width"], meta["height"])
                assert im.info["synthetic"] == str(int(source is None))
                assert im.info["slice_index"] == str(i)
                if kind == "mask":
                    assert set(np.unique(im)) <= {0, 255}
    mesh = json.loads((out / "mesh.json").read_text())
    assert set(mesh) == {"points", "faces", "line"}
    pts, faces, line = (np.array(mesh[k]).reshape(-1, 3) for k in ("points", "faces", "line"))
    assert np.isfinite(pts).all() and np.isfinite(line).all()
    assert faces.dtype.kind == "i" and 0 <= faces.min() <= faces.max() < len(pts)
    edges = np.concatenate([faces[:, [0, 1]], faces[:, [1, 2]], faces[:, [2, 0]]])
    counts = np.unique(np.sort(edges, axis=1), axis=0, return_counts=True)[1]
    assert np.all(counts == 2)
    graph = coo_matrix((np.ones(len(edges)), edges.T), shape=(len(pts),)*2)
    assert connected_components(graph, directed=False, return_labels=False) == 1
    with Image.open(out / "cpr.png") as im:
        assert im.width > im.height and im.getextrema()[1] > 128
    return meta, pts, line


def test_demo(tmp_path):
    meta, pts, line = run(None, tmp_path)
    assert np.ptp(pts, axis=0).min() > 80 and len(line) > 100
    box, = meta["boxes"]
    assert box["slice"] == meta["center"]
    with Image.open(tmp_path / f"slice_{box['slice']}.png") as im:
        x, y, w, h = (box[k] * n for k, n in zip("xywh", im.size*2))
        assert 0 <= x < x+w <= im.width and 0 <= y < y+h <= im.height
        assert im.crop((x, y, x+w, y+h)).getextrema()[1] == 255
    with Image.open(tmp_path / "cpr.png") as im:
        assert np.max(np.asarray(im)[im.height//2-8:im.height//2+8, 100:-100]) == 255


def tube():
    z, y, x = np.indices((24, 42, 52))
    return np.where((x-23-4*np.sin(z/5))**2 + (y-21)**2 < 4**2, 380, 0).astype(np.int16)


@pytest.mark.parametrize("extension,kind", [(".nii", nib.Nifti1Image), (".nii.gz", nib.Nifti2Image)])
def test_reoriented_nifti(tmp_path, extension, kind):
    # Input axes are S, R, P. Output axes are L, P, S.
    source = tmp_path / ("tube" + extension)
    raw = tube()
    affine = np.array([[0, .7, 0, 40], [0, 0, -.8, -10], [1.4, 0, 0, 8], [0, 0, 0, 1.]])
    image = kind((raw[:, :, ::-1]//2).transpose(0, 2, 1), affine)
    image.header.set_slope_inter(2, -10)
    nib.save(image, source)
    loaded = read_volume(source)
    np.testing.assert_array_equal(loaded.data, raw - 10)
    meta, pts, line = run(source, tmp_path / "out")
    assert meta["boxes"] == []
    np.testing.assert_allclose(meta["spacing"], [.7, .8, 1.4])
    with Image.open(tmp_path / "out/slice_1.png") as im:
        world = np.array(json.loads(im.info["affine_lps_mm"]))
    original_ras = affine @ [0, raw.shape[2]-1, 0, 1]
    np.testing.assert_allclose(world[:3, 3], original_ras[:3] * [-1, -1, 1], atol=1e-5)
    assert pts[:, 2].min() < 8 and pts[:, 2].max() > 8 + 23*1.4
    xyz = (line-world[:3, 3]) / meta["spacing"]
    assert np.ptp(xyz[:, 2]) > 20
    assert np.max(np.abs(xyz[2:-2, 0]-23-4*np.sin(xyz[2:-2, 2]/5))) < 2
    assert np.max(np.abs(xyz[2:-2, 1]-21)) < 2


def test_saved_mask_comparison(tmp_path):
    data = tube().transpose(2, 1, 0)
    affine = np.diag([-1., -1., 1., 1.])
    volume = tmp_path / "image.nii"
    reference = tmp_path / "label.nii"
    nib.save(nib.Nifti1Image(data, affine), volume)
    folder = tmp_path / "out"
    run(volume, folder)
    masks = []
    for z in range(data.shape[2]):
        with Image.open(folder / f"mask_{z}.png") as image:
            masks.append(np.asarray(image))
    truth = np.stack(masks).transpose(2, 1, 0)
    nib.save(nib.Nifti1Image(truth, affine), reference)
    assert compare(folder, reference)["dice"] == 1
    affine[2, 3] = 3.
    nib.save(nib.Nifti1Image(truth, affine), reference)
    with pytest.raises(ValueError, match="空间不匹配"):
        compare(folder, reference)


def dicom(directory, mixed=False, positions=None):
    directory.mkdir()
    uid = generate_uid()
    for i, plane in enumerate(tube()):
        ds = pydicom.Dataset()
        ds.file_meta = pydicom.FileMetaDataset()
        ds.file_meta.TransferSyntaxUID = ExplicitVRLittleEndian
        ds.SOPClassUID = CTImageStorage
        ds.SOPInstanceUID = generate_uid()
        ds.SeriesInstanceUID = generate_uid() if i == 0 and mixed else uid
        ds.Modality = "CT"
        ds.ImageOrientationPatient = [1, 0, 0, 0, 1, 0]
        ds.ImagePositionPatient = [12, -4, positions.get(i, 2*i) if positions else 2*i]
        ds.PixelSpacing = [.8, .7]
        ds.Rows, ds.Columns = plane.shape
        ds.BitsAllocated = ds.BitsStored = 16
        ds.HighBit = 15
        ds.PixelRepresentation = 1
        ds.SamplesPerPixel = 1
        ds.PhotometricInterpretation = "MONOCHROME2"
        ds.RescaleSlope, ds.RescaleIntercept = 2, -1024
        ds.PixelData = ((plane+1024)//2).astype("<i2").tobytes()
        ds.save_as(directory / f"{100-i}.dcm", enforce_file_format=True)
    return directory


def test_dicom_position_order_and_hu(tmp_path):
    folder = dicom(tmp_path / "dicom")
    np.testing.assert_array_equal(read_volume(folder).data, tube())
    meta, pts, line = run(folder, tmp_path / "result")
    assert meta["spacing"] == [.7, .8, 2.]
    assert pts[:, 0].min() > 12
    assert np.ptp(line[:, 2]) > 42


@pytest.mark.parametrize("kwargs", [{"mixed": True}, {"positions": {2: 2}}, {"positions": {3: 6.5}}])
def test_bad_dicom(tmp_path, kwargs):
    with pytest.raises(ValueError, match="DICOM"):
        read_volume(dicom(tmp_path / "dcm", **kwargs))


@pytest.mark.parametrize("shape,value", [((8, 8, 8, 2), 0), ((12, 12, 12), np.nan), ((8, 8, 8), 0)])
def test_invalid_or_empty_volume(tmp_path, shape, value):
    src = tmp_path / "wrong.nii"
    nib.save(nib.Nifti1Image(np.full(shape, value, dtype=np.float32), np.eye(4)), src)
    with pytest.raises(ValueError):
        process(src, tmp_path / "output", lambda *_: None)
    assert not (tmp_path / "output").exists()


def test_oversized_or_incomplete_header_and_output_guard(tmp_path):
    src = tmp_path / "bad.nii"
    header = nib.Nifti1Header()
    header["vox_offset"] = 352
    for shape in [(1000, 1000, 1000), (20, 20, 20)]:
        header.set_data_shape(shape)
        src.write_bytes(header.binaryblock + bytes(4))
        with pytest.raises(ValueError):
            read_volume(src)
    with pytest.raises(ValueError, match="输出目录"):
        process(None, tmp_path, lambda *_: None)
    assert src.exists()

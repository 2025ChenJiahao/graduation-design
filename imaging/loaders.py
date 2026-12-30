"""Bounded single-volume readers. Arrays are zyx, affines map xyz to LPS mm."""
from __future__ import annotations

import gzip
import struct
from pathlib import Path
from dataclasses import dataclass

import nibabel as nib
import numpy as np
import pydicom
from pydicom.uid import ExplicitVRBigEndian, ExplicitVRLittleEndian, ImplicitVRLittleEndian

MAX_VOXELS = 128 * 1024**2
MAX_BYTES = 1024**3
MAX_SLICES = 1024


@dataclass
class Volume:
    data: np.ndarray
    affine: np.ndarray

    @property
    def spacing(self):
        return np.linalg.norm(self.affine[:3, :3], axis=0)


def _check_shape(shape):
    if (len(shape) != 3 or min(shape) < 2 or max(shape) > 1536
            or int(np.prod(shape, dtype=np.int64)) > MAX_VOXELS):
        raise ValueError("需单个三维体积，各维 2–1536，最多 134217728 体素")


def _orient(xyz, affine):
    """Reindex to closest axial LPS layout without interpolating intensities."""
    if not np.isfinite(affine).all() or np.max(np.abs(affine[:3, 3])) > 1e6:
        raise ValueError("影像空间坐标无效")
    scale = np.linalg.norm(affine[:3, :3], axis=0)
    if (scale.min() < 0.05 or scale.max() > 20
            or abs(np.linalg.det(affine[:3, :3] / scale)) < 0.95):
        raise ValueError("体素间距或方向矩阵无效，暂不支持大幅剪切")
    orient = nib.orientations.io_orientation(affine)
    transform = affine @ nib.orientations.inv_ornt_aff(orient, xyz.shape)
    data = nib.orientations.apply_orientation(xyz, orient).T
    if data.shape[0] > MAX_SLICES:
        raise ValueError("轴位切片最多 1024 层")
    return Volume(data, transform)


def _nifti(path: Path):
    if path.stat().st_size > MAX_BYTES:
        raise ValueError("NIfTI 文件超过 1 GiB")
    opener = gzip.open if path.name.lower().endswith(".gz") else open
    with opener(path, "rb") as file:
        start = file.read(4)
        headers = {348: nib.Nifti1Header, 540: nib.Nifti2Header}
        size = next((n for n in headers if start in (struct.pack("<I", n), struct.pack(">I", n))), None)
        if size is None:
            raise ValueError("NIfTI 文件头无效")
        # Parse the fixed header only. Never allocate based on extension lengths.
        header = headers[size](binaryblock=start + file.read(size - 4), check=False)
        if bytes(header["magic"])[:3] not in (b"n+1", b"n+2"):
            raise ValueError("仅支持单文件 NIfTI")
        shape = tuple(map(int, header.get_data_shape()))
        _check_shape(shape)
        dtype = header.get_data_dtype()
        if dtype.kind not in "iuf" or dtype.itemsize > 8:
            raise ValueError("仅支持标量整数或浮点 NIfTI")
        offset = int(header["vox_offset"])
        if not size + 4 <= offset <= 16 * 1024**2 or offset != header["vox_offset"]:
            raise ValueError("NIfTI 数据偏移无效或扩展过大")
        unit = header.get_xyzt_units()[0]
        mm = {"meter": 1000., "mm": 1., "micron": 0.001, "unknown": 1.}[unit]
        if header["sform_code"] or header["qform_code"]:
            ras = header.get_best_affine()
        else:
            # No orientation metadata. Assume RAS+, preserve the supplied zooms.
            ras = np.diag([*header.get_zooms(), 1.])
        affine = np.diag([-mm, -mm, mm, 1.]) @ ras
        slope, intercept = header.get_slope_inter()
        file.seek(offset)
        xyz = np.empty(shape, dtype=np.float32, order="F")
        per_plane = shape[0] * shape[1]
        for k in range(shape[2]):
            raw = file.read(per_plane * dtype.itemsize)
            if len(raw) != per_plane * dtype.itemsize:
                raise ValueError("NIfTI 体素数据不完整")
            values = np.frombuffer(raw, dtype=dtype).reshape(shape[:2], order="F")
            xyz[:, :, k] = values
            if slope is not None:
                xyz[:, :, k] *= slope
                xyz[:, :, k] += intercept
        if file.read(1):
            raise ValueError("NIfTI 含额外数据，仅支持单个三维体积")
    return _orient(xyz, affine)


_TAGS = ("Rows Columns PixelSpacing ImagePositionPatient ImageOrientationPatient "
         "SeriesInstanceUID FrameOfReferenceUID Modality NumberOfFrames SamplesPerPixel "
         "BitsAllocated PhotometricInterpretation").split()


def _vector(values, n):
    a = np.asarray(values, dtype=float)
    if a.shape != (n,) or not np.isfinite(a).all():
        raise ValueError("DICOM 空间标签无效")
    return a


def _dicom(directory: Path):
    records = []
    total = 0
    for item in directory.iterdir():
        if item.is_symlink() or not item.is_file():
            raise ValueError("DICOM 目录只允许同一序列的普通文件")
        size = item.stat().st_size
        total += size
        if size > 16 * 1024**2 or total > MAX_BYTES or len(records) >= MAX_SLICES:
            raise ValueError("DICOM 限制为每层 16 MiB、总计 1 GiB、1024 层")
        # Inspect the transfer syntax before the full reader can inflate a dataset.
        syntax = pydicom.filereader.read_file_meta_info(item).TransferSyntaxUID
        if syntax not in (ExplicitVRLittleEndian, ImplicitVRLittleEndian, ExplicitVRBigEndian):
            raise ValueError("仅支持未压缩的单帧 DICOM，请先无损解压")
        ds = pydicom.dcmread(item, stop_before_pixels=True, specific_tags=_TAGS)
        if (getattr(ds, "Modality", "CT") != "CT" or int(getattr(ds, "NumberOfFrames", 1)) != 1
                or ds.SamplesPerPixel != 1 or ds.PhotometricInterpretation != "MONOCHROME2"
                or ds.BitsAllocated not in (8, 16, 32)):
            raise ValueError("仅支持单帧 MONOCHROME2 CT 序列")
        identity = (ds.SeriesInstanceUID, getattr(ds, "FrameOfReferenceUID", None), ds.Rows, ds.Columns)
        ori = _vector(ds.ImageOrientationPatient, 6)
        pix = _vector(ds.PixelSpacing, 2)
        pos = _vector(ds.ImagePositionPatient, 3)
        if not records:
            first, direction, spacing = identity, ori, pix
            basis = direction.reshape(2, 3)
            if not np.allclose(basis @ basis.T, np.eye(2), atol=1e-4) or pix.min() <= 0:
                raise ValueError("DICOM 方向或像素间距无效")
            normal = np.cross(*basis)
        elif (identity != first or not np.allclose(direction, ori, atol=1e-4)
              or not np.allclose(spacing, pix, atol=1e-5)):
            raise ValueError("DICOM 序列混杂或层间几何不一致")
        records.append((float(normal @ pos), pos, item))
    if len(records) < 2:
        raise ValueError("DICOM 序列至少需要两层")
    shape = (len(records), first[2], first[3])
    _check_shape(shape)
    records.sort(key=lambda r: r[0])
    origin = records[0][1]
    step = (records[-1][1] - origin) / (len(records) - 1)
    if normal @ step < .05 or any(
        np.linalg.norm(pos - (origin + k * step)) > min(.05, .1 * (normal @ step))
        for k, (_, pos, _) in enumerate(records)
    ):
        raise ValueError("DICOM 层位置重复、缺层或间距不均")
    affine = np.eye(4)
    affine[:3] = np.column_stack((basis[0] * spacing[1], basis[1] * spacing[0], step, origin))
    data = np.empty(shape, dtype=np.float32)
    for k, (_, _, item) in enumerate(records):
        ds = pydicom.dcmread(item)
        if hasattr(ds, "ModalityLUTSequence"):
            raise ValueError("暂不支持非线性 DICOM 像素映射")
        slope = float(getattr(ds, "RescaleSlope", 1))
        if slope == 0:
            raise ValueError("DICOM 缩放系数无效")
        data[k] = ds.pixel_array
        data[k] *= slope
        data[k] += float(getattr(ds, "RescaleIntercept", 0))
    return _orient(data.T, affine)


def read_volume(path: Path) -> Volume:
    try:
        if path.is_dir():
            volume = _dicom(path)
        elif path.is_file() and path.name.lower().endswith((".nii", ".nii.gz")):
            volume = _nifti(path)
        else:
            raise ValueError("请选择 .nii、.nii.gz 文件或 DICOM 序列目录")
        if not np.isfinite(volume.data).all():
            raise ValueError("影像包含非有限体素值")
        return volume
    except ValueError as exc:
        if type(exc) is ValueError and str(exc).startswith(("请选择", "DICOM", "NIfTI", "仅支持", "影像", "需单个", "轴位", "体素", "暂不")):
            raise
        raise ValueError("影像数据或空间标签无效") from exc
    except Exception as exc:
        raise ValueError("影像读取失败，请检查格式、序列标签及文件完整性") from exc

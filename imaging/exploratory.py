"""Unvalidated, deterministic slice-level attenuation signal screening.

This is deliberately NOT plaque detection, tissue classification or diagnosis.
It compares calibrated source values with the segmentation and never changes
the source volume. Later trained YOLO results use a separate API field.
"""
from __future__ import annotations

import heapq

import numpy as np
from scipy import ndimage as ndi

from .loaders import Volume

METHOD = "density-neighbourhood-v1"
MAX_CANDIDATES = 128
LABELS = ("高密度信号", "中密度信号", "低密度信号")


def screen(volume: Volume, mask: np.ndarray) -> tuple[list[dict], int]:
    """Connected pixel regions of three research-only density signal bands.

    Screen inside the filled contour or within 1.2 mm of the heuristic vessel mask (high density), or
    within its filled, interior contour (relative medium/low density).
    All thresholds are provisional engineering parameters, not definitions of
    calcified, lipid or fibrous plaque. Each item belongs to one axial slice;
    signals across slices are NOT counted as independent lesions.

    At most MAX_CANDIDATES, sorted by slice, are returned. The separate total
    is the number of qualifying slice components before the limit. Ranking by
    area then local contrast only limits display; it is not a probability.
    """
    if mask.shape != volume.data.shape or mask.dtype != bool:
        raise ValueError("分割掩膜与源影像不匹配")
    if not mask.any():
        return [], 0
    pitch = volume.spacing[:2][::-1]  # in-plane y,x spacing
    reference = float(np.median(volume.data[mask]))
    high = max(500.0, reference + 120.0)
    lower = reference - 120.0
    min_pixels = max(3, int(np.ceil(.5 / np.prod(pitch))))
    margins = np.ceil(1.2 / pitch).astype(int) + 2
    height, width = mask.shape[1:]
    structure = np.ones((3, 3), dtype=bool)
    ranked: list[tuple[float, int, dict]] = []
    total = 0
    for z, plane in enumerate(mask):
        if not plane.any():
            continue
        ys, xs = (np.flatnonzero(plane.any(axis=i)) for i in (1, 0))
        y0, x0 = max(0, ys[0] - margins[0]), max(0, xs[0] - margins[1])
        y1, x1 = min(height, ys[-1] + 1 + margins[0]), min(width, xs[-1] + 1 + margins[1])
        region = plane[y0:y1, x0:x1]
        values = volume.data[z, y0:y1, x0:x1]
        # Restrict the neighbourhood to the physical grid, including anisotropic
        # in-plane spacing. Filling interior holes is only an inspection ROI;
        # it never replaces the original mask or the reconstruction.
        filled = ndi.binary_fill_holes(region)
        near = filled | (ndi.distance_transform_edt(~region, sampling=pitch) <= 1.2)
        interior = ndi.distance_transform_edt(filled, sampling=pitch) >= .6
        thresholded = (near & (values >= high),
                       interior & (values >= 145.) & (values <= lower),
                       interior & (values < 145.) & (values <= lower))
        for label, selected in zip(LABELS, thresholded, strict=True):
            if not selected.any():
                continue
            labels, _ = ndi.label(selected, structure=structure)
            sizes = np.bincount(labels.ravel())
            ids = np.flatnonzero(sizes >= min_pixels)
            ids = ids[ids != 0]
            # A bounded display; qualify all regions for the total, but only
            # compute boxes for the largest potentially visible components.
            total_before = total
            total += len(ids)
            ids = ids[np.argsort(-sizes[ids], kind="stable")[:MAX_CANDIDATES]]
            if not len(ids):
                continue
            objects = ndi.find_objects(labels)
            for rank, i in enumerate(ids):
                sy, sx = objects[i - 1]
                mean = float(values[sy, sx][labels[sy, sx] == i].mean(dtype=np.float64))
                n = int(sizes[i])
                candidate = dict(slice=z, start_slice=z, end_slice=z, label=label,
                                 hu=round(mean, 2), voxels=n,
                                 x=(int(x0) + sx.start) / width,
                                 y=(int(y0) + sy.start) / height,
                                 w=(sx.stop - sx.start) / width,
                                 h=(sy.stop - sy.start) / height)
                # Area is the primary criterion; contrast is only a tie-breaker.
                score = n + min(.99, abs(mean-reference)/10000)
                item = (score, total_before + rank, candidate)
                if len(ranked) < MAX_CANDIDATES:
                    heapq.heappush(ranked, item)
                elif item[:2] > ranked[0][:2]:
                    heapq.heapreplace(ranked, item)
    candidates = sorted((entry[2] for entry in ranked),
                        key=lambda b: (b["slice"], b["label"], b["y"], b["x"]))
    return candidates, total

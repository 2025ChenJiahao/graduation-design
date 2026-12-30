"""Deterministic research baseline, without diagnostic or vessel identity claims."""
import numpy as np
from scipy import ndimage as ndi
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import dijkstra
from skimage.measure import marching_cubes

from .loaders import Volume


def transform(xyz, affine):
    return xyz @ affine[:3, :3].T + affine[:3, 3]


def _candidate(data, pitch):
    """Prefer extended, narrow components over bulky pools of contrast."""
    local = ndi.gaussian_filter(data, np.clip(.36 / pitch, .25, 1.5))
    bright = (local >= 145) & (local <= 850)
    if not bright.any():
        raise ValueError("未能提取连通管状候选区，请检查增强程度和 HU 标度")
    box = np.clip(np.round(4.25 / pitch).astype(int), 1, 32) * 2 + 1
    density = ndi.uniform_filter(bright.astype(np.float32), size=box, mode="nearest")
    bright &= density < .38
    del local, density
    labels, count = ndi.label(bright, structure=np.ones((3, 3, 3)))
    if count > 250000:
        raise ValueError("高密度碎片过多，无法可靠重建")
    sizes = np.bincount(labels.ravel())
    ids = np.flatnonzero((sizes >= 12) & (sizes <= 160000))
    ids = ids[ids != 0]
    if not len(ids):
        raise ValueError("没有可重建的独立候选区，请裁剪至冠脉区域后重试")
    regions = ndi.find_objects(labels)
    center = np.array(data.shape) / 2
    ranked = []
    for i in ids[np.argsort(-sizes[ids], kind="stable")[:512]]:
        bounds = regions[i - 1]
        extents = np.array([s.stop - s.start for s in bounds])
        middle = np.array([s.start for s in bounds]) + extents / 2
        lengths = extents * pitch
        length = np.linalg.norm(lengths)
        area = sizes[i] * np.prod(pitch) / length
        offset = np.linalg.norm((middle - center) / center)
        edge = any(region.start == 0 or region.stop == limit for region, limit in zip(bounds, data.shape))
        score = length * np.exp(-offset**2) * min(1., area / 3, 24 / area)
        if edge:
            score *= .15
        ranked.append((score, i, bounds))
    ranked.sort(reverse=True)
    score, chosen, bounds = ranked[0]
    main = labels == chosen
    combined = main.copy()
    if len(ranked)>1 and ranked[1][0] > score*.60:
        combined |= labels == ranked[1][1]
    return combined, main[bounds], bounds


def _medial_path(mask, linear):
    """Find distant tips by graph sweeps, then penalize paths near the wall."""
    voxels = np.argwhere(mask).astype(np.int32)
    index = np.full(mask.shape, -1, np.int32)
    index[tuple(voxels.T)] = np.arange(len(voxels))
    rows, cols, lengths = [], [], []
    for delta in np.ndindex(3, 3, 3):
        dz, dy, dx = (v - 1 for v in delta)
        if (dz, dy, dx) <= (0, 0, 0):
            continue
        a = index[tuple(slice(max(-v, 0), n - max(v, 0)) for n, v in zip(mask.shape, (dz, dy, dx)))]
        b = index[tuple(slice(max(v, 0), n + min(v, 0)) for n, v in zip(mask.shape, (dz, dy, dx)))]
        valid = (a >= 0) & (b >= 0)
        rows.append(a[valid])
        cols.append(b[valid])
        lengths.append(np.full(len(rows[-1]), np.linalg.norm(linear @ [dx, dy, dz])))
    graph = coo_matrix((np.concatenate(lengths), (np.concatenate(rows), np.concatenate(cols))),
                       shape=(len(voxels),) * 2).tocsr()
    graph = graph + graph.T
    start = np.argmax(dijkstra(graph, indices=0))
    end = np.argmax(dijkstra(graph, indices=start))
    pitch = np.linalg.norm(linear, axis=0)[::-1]
    radius = ndi.distance_transform_edt(np.pad(mask, 1), sampling=pitch)[1:-1, 1:-1, 1:-1][mask]
    cost = 1 / (.25 + radius)**2
    graph.data *= .5 * (np.repeat(cost, np.diff(graph.indptr)) + cost[graph.indices])
    _, prev = dijkstra(graph, indices=start, return_predecessors=True)
    path = [end]
    while path[-1] != start:
        path.append(prev[path[-1]])
    xyz = voxels[path, ::-1].astype(float)
    smooth = ndi.gaussian_filter1d(xyz, 1.15, axis=0, mode="nearest")
    good = mask[tuple(np.rint(smooth).astype(int).T[::-1])]
    xyz[good] = smooth[good]
    return xyz


def segment(volume: Volume):
    """Bound working set and restore nearest-neighbour labels on the source grid."""
    data = volume.data
    shape = np.array(data.shape)
    factor = max(1., (data.size / 75_000_000)**(1/3))
    target = np.maximum(2, np.rint(shape / factor).astype(int))
    ratio = (shape - 1) / (target - 1)
    grid = volume.affine @ np.diag([*ratio[::-1], 1.])
    work = ndi.zoom(data, target / shape, order=1) if factor > 1 else data
    selection, main, bounds = _candidate(work, volume.spacing[::-1] * ratio)
    start = np.array([s.start for s in bounds])
    path = _medial_path(main, grid[:3, :3]) + start[::-1]
    if factor > 1:
        selection = ndi.zoom(selection, shape / target, order=0)
    return selection, transform(path, grid)


def _smooth(vertices, triangles):
    # Alternating Laplacian steps suppress staircases with little net shrinkage.
    a = triangles.ravel()
    b = triangles[:, [1, 2, 0]].ravel()
    degree = np.bincount(a, minlength=len(vertices)).clip(min=1)
    for weight in (.5, -.53) * 5:
        mean = np.column_stack([np.bincount(a, weights=v[b], minlength=len(vertices))
                                for v in vertices.T]) / degree[:, None]
        vertices += weight * (mean - vertices)


def surface(field, affine):
    """Positive inside. Pad caps at volume edges and emit outward faces in LPS."""
    bounds = ndi.find_objects((field > 0).view(np.uint8), max_label=1)[0]
    if bounds is None:
        raise ValueError("没有可重建的前景")
    crop = tuple(slice(max(0, s.start - 2), s.stop + 2) for s in bounds)
    origin = np.array([s.start for s in crop])[::-1] - 1
    block = field[crop].astype(np.float32)
    if field.dtype == bool:
        block -= .5
    block = np.pad(block, 1, constant_values=-1. if field.dtype != bool else -.5)
    if np.count_nonzero(block > 0) > 800000:
        raise ValueError("前景过大，请裁剪至目标区域后重试")
    level = -1e-4 if field.dtype == bool else 0.
    step = 1
    while True:
        verts, faces, _, _ = marching_cubes(block, level=level, step_size=step, allow_degenerate=False)
        if len(faces) <= 300000:
            break
        step += 1
        if step > 3:
            raise ValueError("表面过于复杂，请缩小重建区域")
    points = transform(verts[:, ::-1] * 1. + origin, affine)
    _smooth(points, faces)
    tri = points[faces] - points.mean(axis=0)
    if (tri[:, 0] * np.cross(tri[:, 1], tri[:, 2])).sum() < 0:
        faces = faces[:, ::-1]
    return points, faces


def _straighten(line, width):
    distance = np.r_[0., np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]
    if distance[-1] < 1:
        raise ValueError("中心线路径过短，无法拉直")
    length = distance[-1]
    points = np.column_stack([np.interp(np.linspace(0, length, width), distance, v) for v in line.T])
    tangent = np.gradient(points, axis=0)
    tangent /= np.linalg.norm(tangent, axis=1, keepdims=True).clip(min=1e-8)
    # Transport a transverse axis along the curve. No singularity at zero curvature.
    side = np.empty_like(tangent)
    axis = np.array([1., 0., 0.])
    for i, t in enumerate(tangent):
        axis = axis - t * (axis @ t)
        if np.linalg.norm(axis) < 1e-6:
            axis = np.cross(t, np.eye(3)[np.argmin(np.abs(t))])
        axis /= np.linalg.norm(axis)
        side[i] = axis
    return points, side, tangent, length


def cpr(volume, line):
    width = 800
    path, side, tangent, length = _straighten(line, width)
    span = np.clip(length * .24, 8, 42)
    height = int(np.clip(round(span * width / length), 96, 512))
    offsets = np.linspace(-span / 2, span / 2, height)
    plane = path[None] + offsets[:, None, None] * side
    normal = np.cross(tangent, side)
    inverse = np.linalg.inv(volume.affine)
    result = np.full((height, width), -1024., np.float32)
    for depth in np.linspace(-1., 1., 5):
        coords = transform(plane + depth * normal, inverse)
        slab = ndi.map_coordinates(volume.data, coords.T[::-1], order=1, cval=-1024.)
        np.maximum(result, slab.T, out=result)
    return result

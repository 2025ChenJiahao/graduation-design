"""Analytic, synthetic CTA-like scene in millimetres. No patient data."""
import numpy as np
from scipy.interpolate import CubicSpline
from scipy import ndimage as ndi

from .loaders import Volume


# x left, y posterior, z superior. Control points are x, y, z, lumen radius (mm).
_LAD = [(-2,-11,33,2.7), (5,-17,32,2.55), (9,-27,29,2.4), (8,-38,22,2.3),
        (5,-44,12,2.15), (7,-46,0,2), (13,-44,-9,1.9), (17,-40,-19,1.7),
        (24,-33,-30,1.55), (33,-22,-39,1.3), (37,-9,-44,1.1), (34,4,-45,.65)]
_TREE = [
    _LAD,
    # Circumflex and obtuse marginal branches
    [(8,-25,30,2.15),(20,-25,28,2.2),(35,-20,24,2),(47,-10,20,1.9),
     (51,6,17,1.75),(48,20,14,1.6),(40,30,10,1.45),(26,37,7,1.2),(12,39,1,.7)],
    [(19,-25,28,1.4),(28,-32,20,1.25),(37,-34,11,1),(40,-33,3,.65)],
    [(35,-20,24,1.65),(43,-25,14,1.5),(48,-25,6,1.25),(51,-21,-6,1.1),
     (49,-17,-20,.9),(45,-13,-29,.65)],
    [(48,-25,6,1),(44,-30,-3,.9),(42,-30,-14,.65)],
    [(51,6,17,1.75),(56,4,7,1.5),(57,-2,-6,1.4),(54,-2,-17,1.2),
     (48,2,-29,1),(41,3,-39,.55)],
    [(56,4,7,1.1),(57,11,-2,.95),(53,16,-13,.7)],
    [(45,25,12,1.5),(47,28,4,1.4),(46,30,-8,1.15),(42,26,-19,1),
     (42,18,-28,.65)],
    [(30,35,8,1.25),(32,40,-3,1.15),(29,38,-14,1),(30,33,-24,.7)],
    # Diagonals and short septal branches
    [(8,-38,22,1.7),(19,-39,18,1.6),(26,-40,9,1.4),(32,-38,-1,1.25),
     (39,-34,-9,1),(40,-28,-20,.7)],
    [(26,-40,9,1.15),(33,-38,5,.95),(40,-34,1,.6)],
    [(6,-45,6,1.45),(14,-46,1,1.4),(22,-43,-4,1.25),(28,-40,-13,1.1),
     (34,-34,-21,1),(41,-24,-27,.6)],
    [(28,-40,-13,1),(33,-37,-15,.9),(37,-32,-17,.65)],
    [(16,-41,-17,1.15),(24,-39,-20,1),(32,-33,-28,.7)],
    [(5,-44,12,1.1),(2,-36,6,1),(-1,-26,2,.65)],
    [(13,-44,-9,1.1),(10,-36,-14,.95),(10,-26,-18,.65)],
    # Right coronary artery, acute marginals, posterior descending artery
    [(-17,-9,34,2.5),(-24,-15,32,2.35),(-31,-22,25,2.2),(-39,-22,16,2.05),
     (-45,-14,8,2),(-47,-3,2,1.95),(-44,11,-4,1.9),(-36,23,-8,1.85),
     (-22,33,-10,1.8),(-8,37,-10,1.65),(4,38,-8,1.55),(15,36,-10,1.2),(21,35,-15,.7)],
    [(-25,-16,31,1.35),(-24,-25,31,1.2),(-18,-33,27,1),(-8,-36,23,.65)],
    [(-34,-22,22,1.4),(-31,-31,16,1.3),(-26,-37,7,1.05),(-23,-39,-3,.8),(-18,-37,-9,.55)],
    [(-31,-31,16,1.05),(-21,-37,17,.95),(-15,-41,12,.65)],
    [(-44,-16,10,1.65),(-42,-23,1,1.5),(-36,-29,-7,1.25),(-27,-31,-16,1.05),
     (-16,-30,-24,.85),(-7,-26,-30,.55)],
    [(-36,-29,-7,1.05),(-29,-35,-10,.85),(-23,-35,-16,.6)],
    [(-47,-3,2,1.6),(-44,-7,-8,1.4),(-36,-13,-17,1.25),(-25,-16,-26,1.1),
     (-12,-15,-32,.95),(1,-11,-37,.65)],
    [(-36,-13,-17,1),(-25,-22,-21,.9),(-19,-26,-23,.6)],
    [(-42,15,-6,1.35),(-35,13,-15,1.2),(-25,9,-24,1.05),(-14,5,-31,.8),(-5,6,-34,.55)],
    [(-24,32,-10,1.4),(-19,29,-18,1.2),(-12,22,-26,1),(-2,17,-34,.6)],
    [(-5,37,-10,1.65),(-1,34,-18,1.5),(5,27,-27,1.35),(15,20,-35,1.15),
     (22,10,-42,.95),(29,0,-45,.6)],
    [(5,27,-27,1.05),(14,29,-30,.95),(24,27,-32,.6)],
]


def _curve(nodes):
    nodes = np.asarray(nodes, dtype=float)
    s = np.r_[0., np.cumsum(np.linalg.norm(np.diff(nodes[:, :3], axis=0), axis=1))]
    return CubicSpline(s, nodes, bc_type="natural")(np.linspace(0, s[-1], int(s[-1] / .32) + 2))


def _vessels(x, y, z):
    # Union of densely sampled, variable-radius spheres. Use the continuous
    # field directly for subvoxel isosurface extraction and partial-volume edges.
    field = np.full((len(z), len(y), len(x)), -2., np.float32)
    for nodes in _TREE:
        for cx, cy, cz, radius in _curve(nodes):
            d = radius + 1.5
            ix, iy, iz = (slice(*np.searchsorted(v, [c-d, c+d]))
                          for v, c in zip((x, y, z), (cx, cy, cz)))
            r2 = ((x[ix] - cx)**2 + (y[iy, None] - cy)**2 + (z[iz, None, None] - cz)**2)
            roi = field[iz, iy, ix]
            np.maximum(roi, radius - np.sqrt(r2), out=roi)
    # Short aortic root joining the two trees.
    for k, h in enumerate(z):
        if 19 < h < 56:
            r = np.hypot(x + 9 + .12*(h-32), y[:, None] + 6 - .18*(h-32))
            wall = 10.1 + 1.8*np.exp(-((h-33)/6)**2) - r
            base = 10.8 - np.hypot(r, max(0., 32-h))
            np.maximum(field[k], np.minimum(wall, np.minimum(53-h, base) if h < 32 else 53-h), out=field[k])
    # Blend at bifurcations and keep submillimetre tips connected.
    return ndi.gaussian_filter(field, .4, output=field) + .0216


def _anatomy(x, y, z):
    """Stylized axial anatomy. Intensities and anatomy are illustrative only."""
    rng = np.random.default_rng(19)
    data = np.empty((len(z), len(y), len(x)), np.float32)
    X, Y = np.meshgrid(x, y)
    soft = ndi.zoom(rng.normal(0, 13, (len(z)//8, len(y)//8, len(x)//8)).astype("f"),
                    (8, 8, 8), order=1)
    for k, h in enumerate(z):
        plane = data[k]
        plane.fill(-1024)
        thorax = (X/132)**2 + ((Y-7)/101)**2
        plane[thorax < 1] = -90
        plane[thorax < .88] = 46
        plane[thorax < .69] = -65
        # Paired lungs, pleura and ribs
        for sign in (-1, 1):
            lung = ((X - sign*(74 - .18*h))/46)**2 + ((Y-7)/75)**2
            plane[lung < 1.] = 35
            plane[lung < .96] = -740
            for i in range(19):
                t = i*2.4 + .021*h
                radius = .72 + (i % 5)*.38
                cx, cy = sign*(72 + 28*np.sin(t)), 8 + 55*np.cos(t)*(.6+.4*np.sin(i))
                ix, iy = (slice(*np.searchsorted(v, [c-6, c+6])) for v, c in zip((x,y), (cx,cy)))
                vessel = ((X[iy,ix]-cx)/radius)**2 + ((Y[iy,ix]-cy)/(1.4*radius))**2
                plane[iy,ix][(vessel < 1) & (lung[iy,ix] < .94)] = 195
            rib = (thorax > .72) & (thorax < .81) & (np.abs(np.sin(.17*h + .051*Y)) < .55)
            plane[rib & (sign*X > 20)] = 510
            plane[rib & (sign*X > 20) & (thorax > .74) & (thorax < .79)] = 190
        # Sternum, vertebral body, canal, descending aorta
        def ellipse(a, b, rx, ry):
            return ((X-a)/rx)**2 + ((Y-b)/ry)**2
        plane[ellipse(-7,-77,14,5) < 1] = 410
        vertebra = ellipse(-6,71,17,13)
        plane[vertebra < 1] = 600
        plane[vertebra < .78] = 175
        plane[ellipse(-6,95,4,11) < 1] = 410
        for sign in (-1, 1):
            plane[ellipse(-6+sign*14,82,10,4.5) < 1] = 395
        plane[ellipse(-6,88,12,8) < 1] = 430
        plane[ellipse(-6,87,9,6) < 1] = 37
        aorta = ellipse(18+.09*h,56,10,10.5)
        plane[aorta < 1.22] = 68
        plane[aorta < 1] = 348
        # Epicardial fat, myocardium, four nonspherical blood pools
        heart = ellipse(6-.22*h,-2,56,45) + ((h-4)/56)**2
        plane[heart < 1.28] = -86
        plane[heart < 1.02] = 74
        plane[heart < .92] = 104
        plane[heart < .92] += (20*np.cos(X*.16+Y*.08+h*.07))[heart < .92]
        lv = ellipse(23-.19*h, 0+.07*h, 19, 25) + ((h+7)/35)**2
        plane[lv < 1.48] = 88
        inner = lv < .94+.04*np.cos(.55*X+.7*Y+.09*h)
        plane[inner] = 392 - 52*lv[inner]
        rv = ellipse(-11-.15*h,-12,28,22) + ((h-1)/34)**2
        right = (rv < 1+.05*np.sin(X*.5+Y*.25)) & (lv > 1.67)
        plane[right] = 216 - 41*rv[right]
        for a, b, r in [(15, 12, 3.4), (26,-13,3.8), (31,8,2.6)]:
            plane[(ellipse(a-.18*h,b,r,r*1.4) < 1) & (lv < 1)] = 112
        for a, b, value in [(-23,14,168),(9,21,318)]:
            pool = ellipse(a,b,15,14) + ((h-20)/23)**2
            plane[pool < 1.16] = 77
            plane[pool < 1] = value
        plane[(ellipse(-9,-6,10.8,11.2) < 1) & (h > 14)] = 355
        plane[(ellipse(-17,-25,9,9) < 1) & (h > 26)] = 210
        plane += soft[k] + rng.standard_normal(plane.shape, dtype=np.float32)*23
    return ndi.gaussian_filter(data, (.4, .64, .64), output=data)


def phantom():
    x = y = (np.arange(320, dtype=np.float32) - 160) * .64
    z = (np.arange(160, dtype=np.float32) - 80) * .72
    affine = np.diag([.64, .64, .72, 1.])
    affine[:3, 3] = x[0], y[0], z[0]
    field = _vessels(x, y, z)
    data = _anatomy(x, y, z)
    rng = np.random.default_rng(23)
    for k, h in enumerate(z):
        alpha = np.clip(field[k] / 1.05 + .5, 0., 1.)
        data[k] += alpha * (418 + rng.standard_normal(alpha.shape, dtype=np.float32)*8 - data[k])
        if abs(h) < 4:
            focus = ((x-8.6+.36*h)/1.28)**2 + ((y[:, None]+46.4)/1.52)**2 + (h/2.7)**2
            data[k] += np.clip(1.45-focus, 0, 1) * 620
    center = len(z)//2
    box = dict(slice=center, label="钙化示例（合成）", confidence=1.0,
               x=(8.6-x[0]-9)/(.64*len(x)), y=(-46.4-y[0]-9)/(.64*len(y)),
               w=18/(.64*len(x)), h=18/(.64*len(y)))
    box.update(x=float(box["x"]), y=float(box["y"]))
    return Volume(data, affine), field, _curve(_LAD)[:, :3], box

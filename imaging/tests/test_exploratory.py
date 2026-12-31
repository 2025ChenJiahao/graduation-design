"""Real intensity-derived signals from synthetic, nonclinical arrays."""
import numpy as np

from imaging.exploratory import LABELS, MAX_CANDIDATES, screen
from imaging.loaders import Volume


def synthetic_tube(depth=40):
    z, y, x = np.indices((depth, 64, 64))
    mask = ((x - 31)**2 + (y - 30)**2 < 4.5**2) & (z > 1) & (z < depth-2)
    data = np.where(mask, 380., -100.).astype(np.float32)
    return data, mask


def test_density_signals_are_separate_and_source_unchanged():
    data, mask = synthetic_tube()
    empty, total = screen(Volume(data, np.diag([.7, .7, 1.2, 1.])), mask)
    assert empty == [] and total == 0
    for z, hu in [(10, 850), (20, 210), (30, 80)]:
        data[z:z+2, 29:32, 30:33] = hu
    # Internal loss of signal can make a hole in the segmented region.
    mask[30:32, 29:32, 30:33] = False
    # Unrelated high-density area outside the mask neighbourhood is ignored.
    data[15:17, 4:8, 5:9] = 1000
    old_data, old_mask = data.copy(), mask.copy()
    candidates, total = screen(Volume(data, np.diag([.7, .7, 1.2, 1.])), mask)
    assert total == len(candidates) == 6
    assert {b["label"] for b in candidates} == set(LABELS)
    for b in candidates:
        expect_hu = (850 if b["slice"] in (10, 11) else
                     210 if b["slice"] in (20, 21) else 80)
        assert b["hu"] == expect_hu
        assert b["start_slice"] == b["end_slice"] == b["slice"]
        assert b["voxels"] == 9 and "confidence" not in b
        assert b["x"] == 30/64 and b["y"] == 29/64
        assert b["w"] == b["h"] == 3/64
    np.testing.assert_array_equal(data, old_data)
    np.testing.assert_array_equal(mask, old_mask)


def test_bound_and_empty_semantics():
    data, mask = synthetic_tube(160)
    data[2:-2, 29:32, 30:33] = 850
    candidates, total = screen(Volume(data, np.eye(4)), mask)
    assert total == 156
    assert len(candidates) == MAX_CANDIDATES
    assert all(b["label"] == "高密度信号" for b in candidates)
    assert screen(Volume(data, np.eye(4)), np.zeros_like(mask)) == ([], 0)

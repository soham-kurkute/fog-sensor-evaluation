import numpy as np
import pytest

from fogeval.data import CLEAR, Recording, load
from fogeval.metrics import (beam_index, beam_outcomes, bev_map, counts_per_frame, map_correlation, reference,
                             relative_change)


def blickfeld(distances, frames):
    """Every beam i looks along x and measures distances[i] in every frame (nan = no return)."""
    rows, counts = [], []
    for _ in range(frames):
        ids = np.flatnonzero(~np.isnan(distances))
        rows.append(np.column_stack([distances[ids], 0 * ids, 0 * ids, 0 * ids + 100, ids]))
        counts.append(len(ids))
    return Recording("blickfeld", np.concatenate(rows).astype(np.float32), np.array(counts))


def test_frame_numbers_and_range_bins():
    r = Recording("radar", np.array([[3, 4, 0, 0, 1], [1, 0, 0, 0, 1], [0, 0, 2, 0, 1]], np.float32), np.array([1, 0, 2]))
    assert r.frame.tolist() == [0, 2, 2]
    assert r.range.tolist() == [5, 1, 2]
    assert counts_per_frame(r, 0, 3).tolist() == [0, 0, 2]
    assert counts_per_frame(r, 5, np.inf).tolist() == [1, 0, 0]


def test_relative_change():
    r = relative_change(np.full(100, 200.0), np.full(100, 150.0))
    assert r["change_pct"] == pytest.approx(-25)
    assert r["ci95"] == pytest.approx([-25, -25])


def test_beam_outcomes_same_closer_missing():
    clear = blickfeld(np.array([5.0, 5.0, 5.0, 5.0]), 10)
    fog = blickfeld(np.array([5.1, 2.0, np.nan, 9.0]), 20)
    ref = reference(beam_index(clear), clear.range, clear.data[:, :3], 10, 4, 1)
    assert ref.static.all()
    out = beam_outcomes(ref, beam_index(fog), fog.range, 20, ref.static)
    assert [out[k] for k in ("same_surface", "closer", "missing", "farther")] == pytest.approx([0.25] * 4)


def test_moving_target_is_not_static():
    a, b = blickfeld(np.array([5.0, 5.0]), 5), blickfeld(np.array([5.0, 3.0]), 5)
    data = np.concatenate([a.data, b.data])
    r = Recording("blickfeld", data, np.full(10, 2))
    ref = reference(beam_index(r), r.range, data[:, :3], 10, 2, 1)
    assert ref.static.tolist() == [True, False]


def test_velodyne_beam_index():
    az = np.radians([10.1, 10.3, 10.5, -0.1])
    data = np.column_stack([np.cos(az), np.sin(az), 0 * az, 0 * az, [2, 2, 2, 0], 0 * az])
    i = beam_index(Recording("velodyne", data, np.array([4])))
    assert i[0] == i[1] and i[2] == i[1] + 1 and i[3] == 899


def test_map_correlation():
    rng = np.random.default_rng(0)
    data = np.column_stack([rng.uniform(0, 30, 500), rng.uniform(-30, 30, 500), np.zeros((500, 3))])
    m = bev_map(Recording("radar", data, np.array([250, 250])), np.arange(2))
    assert map_correlation(m, m) == pytest.approx(1)
    assert m.sum() * 2 == 500


def test_load_csv_sorts_frames_by_number(tmp_path):
    folder = tmp_path / CLEAR / "radar"
    folder.mkdir(parents=True)
    (folder / "000010.csv").write_text("9 0 0 0 1\n")
    (folder / "000002.csv").write_text("1 0 0 0 1\n2 0 0 0 1\n")
    r = load(tmp_path, "clear", "radar")
    assert r.counts.tolist() == [2, 1]
    assert r.range.tolist() == [1, 2, 9]

"""Clear-vs-fog comparison: point counts, intensities and beam-by-beam matching."""
from dataclasses import dataclass

import numpy as np

RANGE_BINS = {"0-3 m": (0, 3), "3-10 m": (3, 10), "> 10 m": (10, np.inf), "> 2 m": (2, np.inf), "all": (0, np.inf)}
FINE_BINS = ((0, 2), (2, 4), (4, 6), (6, 8), (8, 10), (10, 15), (15, 20), (20, 30))
TOLERANCE = 0.3  # m, a return this close to the clear distance counts as "same surface"


# ---------- 1) points and intensity per range ----------

def counts_per_frame(rec, lo, hi):
    r = rec.range
    return np.bincount(rec.frame[(r >= lo) & (r < hi)], minlength=rec.n_frames)


def block_means(per_frame, block):
    n = len(per_frame) // block * block
    return per_frame[:n].reshape(-1, block).mean(axis=1)


def relative_change(clear, fog, block=25, n_boot=5000, seed=0):
    """Change of the mean in percent with a 95 % bootstrap interval.

    Neighbouring frames are nearly identical, so whole blocks of frames are
    resampled instead of single frames. The interval covers the variation inside
    these two recordings, not the variation between different fogs.
    """
    rng = np.random.default_rng(seed)
    a, b = block_means(clear, block), block_means(fog, block)
    ma = a[rng.integers(0, len(a), (n_boot, len(a)))].mean(axis=1)
    mb = b[rng.integers(0, len(b), (n_boot, len(b)))].mean(axis=1)
    lo, hi = np.percentile(100 * (mb / ma - 1), [2.5, 97.5])
    return {"clear": float(clear.mean()), "fog": float(fog.mean()),
            "change_pct": float(100 * (fog.mean() / clear.mean() - 1)), "ci95": [float(lo), float(hi)]}


def mean_intensity(rec, lo, hi):
    r = rec.range
    sel = (r >= lo) & (r < hi)
    return float(rec.intensity[sel].mean(dtype=np.float64)) if sel.any() else float("nan")


# ---------- 2) beam-by-beam matching (lidars only) ----------

AZIMUTH_STEP = 0.4  # deg, two Velodyne firings per frame
N_AZIMUTH = round(360 / AZIMUTH_STEP)


def beam_index(rec):
    """Number of the laser direction of every point: the same direction has the same number in every frame."""
    if rec.sensor == "blickfeld":
        return rec.data[:, 4].astype(int)
    if rec.sensor == "velodyne":
        az = np.degrees(np.arctan2(rec.data[:, 1], rec.data[:, 0])) % 360
        return rec.data[:, 4].astype(int) * N_AZIMUTH + (az / AZIMUTH_STEP).astype(int) % N_AZIMUTH
    raise ValueError(f"{rec.sensor} has no fixed beams")


def n_beams(sensor):
    return {"blickfeld": 9504, "velodyne": 16 * N_AZIMUTH}[sensor]


def shots_per_frame(sensor):
    return {"blickfeld": 1, "velodyne": 2}[sensor]


@dataclass
class Reference:
    """What every beam hits without fog."""
    static: np.ndarray     # beam always returns, always from the same distance
    distance: np.ndarray   # median distance
    per_frame: np.ndarray  # returns per frame
    point: np.ndarray      # mean 3D point


def reference(beam, distance, xyz, n_frames, n, shots, min_return=0.9, max_spread=0.1):
    order = np.lexsort((distance, beam))
    b, d = beam[order], distance[order]
    start = np.searchsorted(b, np.arange(n))
    count = np.searchsorted(b, np.arange(n), side="right") - start

    def quantile(p):
        idx = np.minimum(start + (p * np.maximum(count - 1, 0)).astype(int), len(d) - 1)
        return np.where(count > 0, d[idx], np.nan)

    spread = quantile(0.9) - quantile(0.1)
    static = (count >= min_return * n_frames * shots) & (np.nan_to_num(spread, nan=np.inf) < max_spread)
    point = np.stack([np.bincount(beam, xyz[:, k], n) for k in range(3)], axis=1) / np.maximum(count, 1)[:, None]
    return Reference(static, quantile(0.5), count / n_frames, point)


def beam_outcomes(ref, beam, distance, n_frames, select, tol=TOLERANCE):
    """Share of the reference returns that come back from the same surface, from closer, from farther, or not at all."""
    expected = ref.per_frame[select].sum() * n_frames
    delta = (distance - ref.distance[beam])[select[beam]]
    same = np.count_nonzero(np.abs(delta) <= tol) / expected
    closer = np.count_nonzero(delta < -tol) / expected
    farther = np.count_nonzero(delta > tol) / expected
    return {"beams": int(select.sum()), "same_surface": same, "closer": closer, "farther": farther,
            "missing": 1 - same - closer - farther}


# ---------- 3) radar: is the picture of the room still the same? ----------

def bev_map(rec, frames, cell=0.5, extent=30.0):
    """Mean number of points per frame in every bird's-eye-view cell."""
    sel = np.isin(rec.frame, frames)
    n = int(2 * extent / cell)
    h, _, _ = np.histogram2d(rec.data[sel, 0], rec.data[sel, 1], bins=(n // 2, n), range=((0, extent), (-extent, extent)))
    return h / len(frames)


def map_correlation(a, b):
    used = (a > 0) | (b > 0)
    return float(np.corrcoef(a[used], b[used])[0, 1])

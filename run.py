"""Influence of fog on two lidars and a radar: python run.py --data data --out results"""
import argparse
import json
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

from fogeval import figures
from fogeval.data import SENSORS, load
from fogeval.metrics import (FINE_BINS, RANGE_BINS, beam_index, beam_outcomes, bev_map, counts_per_frame,
                             map_correlation, mean_intensity, n_beams, reference, relative_change, shots_per_frame)

ap = argparse.ArgumentParser()
ap.add_argument("--data", default="data")
ap.add_argument("--out", default="results")
a = ap.parse_args()
out = Path(a.out)
(out / "figures").mkdir(parents=True, exist_ok=True)

rec = {s: {c: load(a.data, c, s) for c in ("clear", "fog")} for s in SENSORS}
res = {"frames": {s: [rec[s]["clear"].n_frames, rec[s]["fog"].n_frames] for s in SENSORS},
       "points": {}, "intensity": {}, "beams": {}, "beams_clear_control": {}}

for s in SENSORS:
    clear, fog = rec[s]["clear"], rec[s]["fog"]
    res["points"][s] = {name: relative_change(counts_per_frame(clear, *b), counts_per_frame(fog, *b))
                        for name, b in RANGE_BINS.items()}
    res["intensity"][s] = {name: {"clear": mean_intensity(clear, *b), "fog": mean_intensity(fog, *b)}
                           for name, b in RANGE_BINS.items()}

refs, hits = {}, {}
for s in ("velodyne", "blickfeld"):
    clear, fog = rec[s]["clear"], rec[s]["fog"]
    n, shots, half = n_beams(s), shots_per_frame(s), clear.n_frames // 2
    beam, dist, first = beam_index(clear), clear.range, clear.frame < half
    # Reference = first half of the clear recording. The second half is the control: same method, no fog.
    ref = refs[s] = reference(beam[first], dist[first], clear.data[first, :3], half, n, shots)
    fog_beam, fog_dist = beam_index(fog), fog.range
    hits[s] = (fog_beam, fog_dist)
    for lo, hi in FINE_BINS + ((2, 30),):
        sel = ref.static & (ref.distance >= lo) & (ref.distance < hi)
        if sel.sum() < 30:
            continue
        key = f"{lo}-{hi} m"
        r = beam_outcomes(ref, fog_beam, fog_dist, fog.n_frames, sel)
        near_same = sel[fog_beam] & (np.abs(fog_dist - ref.distance[fog_beam]) <= 0.3)
        r["intensity_clear"] = float(clear.intensity[first & sel[beam]].mean(dtype=np.float64))
        r["intensity_fog_same_surface"] = (float(fog.intensity[near_same].mean(dtype=np.float64))
                                           if near_same.any() else None)
        res["beams"].setdefault(s, {})[key] = r
        res["beams_clear_control"].setdefault(s, {})[key] = beam_outcomes(
            ref, beam[~first], dist[~first], clear.n_frames - half, sel)

# Fair lidar comparison: only surfaces that both lidars see without fog
res["beams_common_surfaces"] = {}
for s, other in (("velodyne", "blickfeld"), ("blickfeld", "velodyne")):
    ref, ro = refs[s], refs[other]
    gap, _ = cKDTree(ro.point[ro.static]).query(ref.point)
    for lo, hi in ((2, 10), (10, 15), (15, 30)):
        sel = ref.static & (gap < 0.25) & (ref.distance >= lo) & (ref.distance < hi)
        if sel.sum() >= 30:
            res["beams_common_surfaces"].setdefault(s, {})[f"{lo}-{hi} m"] = beam_outcomes(
                ref, *hits[s], rec[s]["fog"].n_frames, sel)

clear, fog = rec["radar"]["clear"], rec["radar"]["fog"]
every = np.arange(500)
h1, h2 = every[:250], every[250:]
res["radar_map_correlation"] = {
    "clear first half vs clear second half": map_correlation(bev_map(clear, h1), bev_map(clear, h2)),
    "fog first half vs fog second half": map_correlation(bev_map(fog, h1), bev_map(fog, h2)),
    "clear first half vs fog first half": map_correlation(bev_map(clear, h1), bev_map(fog, h1)),
    "clear second half vs fog second half": map_correlation(bev_map(clear, h2), bev_map(fog, h2))}

(out / "summary.json").write_text(json.dumps(res, indent=1))
figures.make_all(rec, res, out / "figures")

for s in SENSORS:
    for name, r in res["points"][s].items():
        i = res["intensity"][s][name]
        print(f"{s:10}{name:8} points {r['clear']:8.0f} -> {r['fog']:8.0f} {r['change_pct']:+6.1f} % "
              f"[{r['ci95'][0]:+.1f}, {r['ci95'][1]:+.1f}]   intensity {i['clear']:7.1f} -> {i['fog']:7.1f}")
for block in ("beams", "beams_clear_control", "beams_common_surfaces"):
    print(block)
    for s, rows in res[block].items():
        for key, r in rows.items():
            print(f"  {s:10}{key:9} beams {r['beams']:5} same {r['same_surface']:.3f} closer {r['closer']:.3f} "
                  f"farther {r['farther']:.3f} missing {r['missing']:.3f}")
print(json.dumps(res["radar_map_correlation"], indent=1))

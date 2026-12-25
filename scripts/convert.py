"""Optional: cache the csv files as npz, so later runs load in seconds.

python scripts/convert.py <folder with the two recordings> data
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fogeval.data import CLEAR, FOG, SENSORS, load_csv  # noqa: E402

src, out = Path(sys.argv[1]), Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)
for condition, name in (("clear", CLEAR), ("fog", FOG)):
    for sensor in SENSORS:
        rec = load_csv(src / name / sensor, sensor)
        np.savez_compressed(out / f"{condition}_{sensor}.npz", data=rec.data, counts=rec.counts)
        print(condition, sensor, rec.n_frames, "frames", len(rec.data), "points")

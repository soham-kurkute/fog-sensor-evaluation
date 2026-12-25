"""Loading of the RWU / SensorFusionFog recordings.

One recording is a folder of numbered csv files per sensor (space separated, no header):

    <root>/<recording>/<sensor>/000000.csv

Column meaning (x, y, z are in metres, all sensors share the Velodyne frame):
    velodyne : x y z intensity ring time
    blickfeld: x y z intensity beam_id
    radar    : x y z doppler intensity_db
"""
from dataclasses import dataclass
from pathlib import Path

import numpy as np

SENSORS = ("velodyne", "blickfeld", "radar")
CLEAR = "c_building_pedestrian_clear_anon"
FOG = "c_building_pedestrian_fog_anon"
INTENSITY_COLUMN = {"velodyne": 3, "blickfeld": 3, "radar": 4}


@dataclass
class Recording:
    sensor: str
    data: np.ndarray    # all points of all frames, original columns
    counts: np.ndarray  # points per frame

    @property
    def n_frames(self):
        return len(self.counts)

    @property
    def frame(self):
        """Frame number of every point."""
        return np.repeat(np.arange(self.n_frames), self.counts)

    @property
    def range(self):
        """Euclidean distance of every point in metres."""
        return np.linalg.norm(self.data[:, :3], axis=1)

    @property
    def intensity(self):
        return self.data[:, INTENSITY_COLUMN[self.sensor]]


def load_csv(folder, sensor):
    files = sorted(Path(folder).glob("*.csv"), key=lambda p: int(p.stem))
    if not files:
        raise FileNotFoundError(f"no csv files in {folder}")
    frames = [np.loadtxt(f, ndmin=2, dtype=np.float32) for f in files]
    counts = np.array([len(f) for f in frames])
    return Recording(sensor, np.concatenate([f for f in frames if len(f)]), counts)


def load(root, condition, sensor):
    """condition is 'clear' or 'fog'. Uses the npz cache if scripts/convert.py was run."""
    root = Path(root)
    cache = root / f"{condition}_{sensor}.npz"
    if cache.exists():
        with np.load(cache) as z:
            return Recording(sensor, z["data"], z["counts"])
    return load_csv(root / {"clear": CLEAR, "fog": FOG}[condition] / sensor, sensor)

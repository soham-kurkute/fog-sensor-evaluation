# Influence of fog on lidar and radar

How much do two lidars and a radar still see when a room is filled with fog? The same
scene was recorded once without and once with fog. This project compares the two
recordings **sensor by sensor and laser beam by laser beam**: which points disappear,
which are false returns from the fog itself, and up to which distance the measurement
can still be trusted.

Course project, *Lidar and Radar Systems*, M.Sc. Mechatronics, RWU Hochschule
Ravensburg-Weingarten (hands-on task 1). Data: RWU / SensorFusionFog dataset, indoor
recordings `c_building_pedestrian_clear_anon` and `c_building_pedestrian_fog_anon`,
500 frames each, about 35 million points in total.

![Bird's-eye view without and with fog](results/figures/birds_eye.png)

## Results

**Points per frame, without fog → with fog**

| Distance | Velodyne Puck (lidar) | Blickfeld Cube 1 (lidar) | TI cascade radar |
|---|---|---|---|
| all | 28,138 → 23,252 (−17 %) | 9,441 → 8,312 (−12 %) | 395 → 379 (−4 %) |
| 0–3 m | 19,751 → 19,659 (−0.5 %) | 1,152 → 1,580 (**+37 %**) | 41 → 38 (−7 %) |
| 3–10 m | 4,136 → 2,949 (−29 %) | 2,868 → 2,873 (+0.2 %) | 106 → 104 (−1 %) |
| > 10 m | 4,252 → 644 (**−85 %**) | 5,420 → 3,859 (−29 %) | 248 → 237 (−5 %) |
| mean intensity, all | 46.7 → 43.4 (−7 %) | 1,764 → 273 (**−85 %**) | 30.3 → 30.0 (−1 %) |

**Laser beams that still measure the right surface in fog** (within 0.3 m of the distance without fog)

| Surface distance | Velodyne | Blickfeld |
|---|---|---|
| 2–4 m | 98 % | 99 % |
| 4–6 m | 87 % | 98 % |
| 6–8 m | 31 % | 96 % |
| 10–15 m | 27 % | 89 % |
| 15–20 m | 4 % | 65 % |
| 20–30 m | 0 % | 0.3 % |

![What happens to the laser beams](results/figures/beam_outcomes.png)

**What this means**

1. **The total number of points hides the problem.** The Velodyne loses only 17 % of all
   points, but 58 % of its points without fog lie within 2 m, mostly on the walls right
   behind the robot, where fog has almost no effect. Beyond 10 m it loses 85 %.
2. **The two lidars fail differently.** The Velodyne mostly gives *no* return. The
   Blickfeld also gives *wrong* returns: on surfaces 20–30 m away, 28 % of its beams
   report a point in front of the surface (0.6 % without fog). Such points look like
   obstacles, which is a different risk for a vehicle than a missing point.
3. **On surfaces both lidars can see, the Blickfeld reaches further.** At 10–15 m it still
   measures 90 % of the beams correctly, the Velodyne 19 %.
4. **The radar is almost unaffected:** −4 % points and −1 % mean intensity. It has about
   24 to 71 times fewer points than the lidars, so it complements them and does not replace them.

## How it works

1. **Loading.** One csv per sensor and frame. `x y z` are in metres in a common frame.
   The dataset does not name the other columns; here they are read as intensity, ring and
   time (Velodyne), intensity and beam number (Blickfeld), Doppler speed and signal
   strength in dB (radar), based on their value ranges.
2. **Range statistics.** Every point is sorted by its distance and counted per frame.
   95 % intervals (in `results/summary.json`) come from resampling blocks of 25 frames,
   because neighbouring frames are almost identical.
3. **Beam matching.** Robot and room are the same in both recordings, so each laser
   direction can be followed from one to the other: by beam number for the Blickfeld, by
   ring and azimuth (0.4° steps) for the Velodyne. A beam is used only if it hits a
   *static* surface without fog (a return in at least 90 % of the frames, spread below
   0.1 m). Beams crossed by the walking person drop out this way.
4. **Outcome per beam in fog:** same surface (±0.3 m), closer (false return), or nothing.
5. **Control.** The reference comes from the first half of the clear recording. The same
   method on the *second half of the clear recording* finds the same surface for 99.8 %
   (Velodyne) and 97.9 % (Blickfeld) of the beams at 2–30 m. So the losses above come
   from the fog and not from the method.

![Points over distance](results/figures/range_histogram.png)

## Why fog affects the sensors so differently

- **Lidar** uses near-infrared light (about 0.9 µm). Fog droplets are as large as or larger
  than this wavelength and scatter it strongly. The light is weakened on the way to the
  surface *and* back, so the loss grows with distance. Light scattered back by droplets
  close to the sensor can be reported as a point.
- **Radar** at 76–81 GHz has a wavelength of about 4 mm, far larger than a droplet. The
  wave passes almost undisturbed.
- Weak echoes vanish first. The Velodyne sees the floor at 6–8 m at a flat angle, so little
  light comes back. This is why 6–8 m is hardly better than the walls at 10–15 m.

## Comparison with the dataset paper

| Change in fog | Paper (1,000 frames) | Here (500 frames) |
|---|---|---|
| Velodyne, points per frame | −14.4 % | −17.4 % |
| Blickfeld, points per frame | −6.8 % | −12.0 % |
| Blickfeld, mean intensity | −79.4 % | −84.5 % |
| Radar, mean intensity | 0.95 % change | −0.94 % |

The direction and order agree. The paper used more frames than the two recordings
provided for this task, so the values are not expected to be identical.

## Limits

- One room, one fog-machine fog, one recording each. Its droplets differ from natural fog,
  and the fog density was not measured, so the distances above are **not** general
  visibility limits of these sensors.
- The intervals describe the variation within the two recordings, not between fogs.
- The bird's-eye pattern of the radar correlates 0.96 between two halves of one recording,
  but only about 0.8 between clear and fog. Points and intensity barely change, but the
  pattern does. The person walks differently in the two recordings, and this data alone
  cannot separate that from a fog effect.
- Radar points cannot be matched beam by beam, because it has no fixed beams.

## Run it

```bash
pip install -r requirements.txt
python scripts/convert.py <folder with the two recordings> data   # optional cache, once
python run.py --data data --out results
python -m pytest -q
```

`--data` also accepts the original csv folder directly. All numbers are in `results/summary.json`.

Dataset (not included here): F. Berens, Y. Koschinski, T. Kastriot, K. Amoussou, M. Reischl,
S. Elser, *SensorFusionFog: Comparing different Sensors for autonomous driving regarding fog
and object detection*, 2024.

"""Figures for the README."""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

CLEAR, FOG = "#257de0", "#f47230"
SAME, CLOSER, MISSING = "#00b894", "#6a4ce2", "#d9d9d9"
INK, MUTED = "#191919", "#666666"
NAMES = {"velodyne": "Velodyne Puck (lidar)", "blickfeld": "Blickfeld Cube 1 (lidar)", "radar": "TI cascade radar"}
plt.rcParams.update({"font.size": 11, "text.color": INK, "axes.labelcolor": MUTED, "xtick.color": MUTED,
                     "ytick.color": MUTED, "axes.edgecolor": "#bbbbbb", "axes.spines.top": False,
                     "axes.spines.right": False, "axes.titlelocation": "left", "axes.titlesize": 11.5})


def birds_eye(rec, path, frame=100):
    fig, axs = plt.subplots(2, 3, figsize=(13, 8.6), sharex=True, sharey=True, constrained_layout=True)
    for j, (sensor, name) in enumerate(NAMES.items()):
        n = 20 if sensor == "radar" else 1
        for i, (cond, color) in enumerate((("clear", CLEAR), ("fog", FOG))):
            r = rec[sensor][cond]
            sel = (r.frame >= frame) & (r.frame < frame + n)
            axs[i, j].scatter(r.data[sel, 0], r.data[sel, 1], s=1.6, c=color, linewidths=0)
            axs[i, j].set_title(f"{name}, {'no fog' if cond == 'clear' else 'fog'}\n"
                                f"{n} frame{'s' if n > 1 else ''}", color=INK)
            axs[i, j].set_aspect("equal")
            axs[i, j].grid(color="#eeeeee", lw=0.7)
            axs[i, j].set_axisbelow(True)
    axs[0, 0].set(xlim=(-2, 27), ylim=(-16, 13))
    for ax in axs[1]:
        ax.set_xlabel("x forward (m)")
    for ax in axs[:, 0]:
        ax.set_ylabel("y left (m)")
    fig.savefig(path, dpi=110)
    plt.close(fig)


def range_histogram(rec, path, start=2, stop=28):
    edges = np.arange(start, stop + 1)
    fig, axs = plt.subplots(1, 3, figsize=(13, 4), constrained_layout=True)
    for ax, (sensor, name) in zip(axs, NAMES.items()):
        for cond, color in (("clear", CLEAR), ("fog", FOG)):
            r = rec[sensor][cond]
            h = np.histogram(r.range, edges)[0] / r.n_frames
            ax.stairs(h, edges, color=color, lw=2, label="no fog" if cond == "clear" else "fog")
        ax.set_title(name)
        ax.set_xlabel("distance (m)")
        ax.set_ylim(bottom=0)
        ax.grid(axis="y", color="#eeeeee", lw=0.7)
        ax.set_axisbelow(True)
    axs[0].set_ylabel("points per frame and metre")
    axs[0].legend(frameon=False)
    fig.savefig(path, dpi=110)
    plt.close(fig)


def beam_bars(res, path):
    keys = ["2-4 m", "4-6 m", "6-8 m", "8-10 m", "10-15 m", "15-20 m", "20-30 m"]
    fig, axs = plt.subplots(1, 2, figsize=(13, 4.8), sharey=True, constrained_layout=True)
    for ax, sensor in zip(axs, ("velodyne", "blickfeld")):
        for x, key in enumerate(keys):
            r = res["beams"][sensor].get(key)
            if r is None:
                ax.text(x, 3, "too few\nbeams", ha="center", va="bottom", color=MUTED, fontsize=9)
                continue
            parts = 100 * np.clip([r["same_surface"], r["closer"], r["missing"] + r["farther"]], 0, None)
            bottom = 0
            for value, color, label in zip(parts, (SAME, CLOSER, MISSING),
                                           ("still measures the right surface", "false return in front of it",
                                            "no usable return")):
                ax.bar(x, value, 0.68, bottom=bottom, color=color, edgecolor="white", lw=1.5,
                       label=label if x == 0 else None)
                bottom += value
            ax.text(x, 101.5, f"{parts[0]:.0f} %", ha="center", va="bottom", color=INK, fontsize=10)
        ax.set_xticks(range(len(keys)), [k.replace("-", "–") for k in keys])
        ax.set_ylim(0, 110)
        ax.set_title(NAMES[sensor], pad=10)
        ax.set_xlabel("distance of the surface without fog")
    axs[0].set_ylabel("share of laser beams in fog (%)")
    fig.legend(*axs[1].get_legend_handles_labels(), loc="outside upper center", ncol=3, frameon=False)
    fig.savefig(path, dpi=110)
    plt.close(fig)


def make_all(rec, res, folder):
    birds_eye(rec, folder / "birds_eye.png")
    range_histogram(rec, folder / "range_histogram.png")
    beam_bars(res, folder / "beam_outcomes.png")

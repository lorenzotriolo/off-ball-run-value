"""Vector figures of report/report.pdf: column width, serif type, no titles (the captions carry them).

Reads reports/ and, for the example, the clips already stored in app/index.html.
"""
import json
import logging
import re

import matplotlib
import numpy as np
import pandas as pd

from offball.paths import REPORTS, ROOT
from offball.run_value import GX, GY

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402

BLUE, ORANGE, INK, MUTED = "#257de0", "#f47230", "#000000", "#777777"
WIDTH = 3.35  # inches, one column
EXAMPLE = ("overlap", "typical")  # the median overlap, not a spectacular one
logging.getLogger("fontTools").setLevel(logging.ERROR)  # cmr10 carries dates that fontTools finds odd
plt.rcParams.update({"font.family": "serif", "font.serif": ["cmr10"], "mathtext.fontset": "cm", "axes.formatter.use_mathtext": True, "font.size": 8,
                     "axes.linewidth": 0.5, "xtick.major.width": 0.5, "ytick.major.width": 0.5, "xtick.major.size": 2.5, "ytick.major.size": 2.5,
                     "axes.spines.top": False, "axes.spines.right": False, "pdf.fonttype": 42})


def save(fig, name):
    fig.savefig(ROOT / f"report/figures/{name}.pdf", bbox_inches="tight", pad_inches=0.02, metadata={"CreationDate": None})  # no date, so that reruns are identical
    plt.close(fig)


def label(s):
    return s.replace("_", " ").capitalize()


def cost():
    d = pd.read_csv(REPORTS / "phase3_run_cost.csv").sort_values("hi_metres")
    fig, ax = plt.subplots(figsize=(WIDTH, 2.05))
    y = np.arange(len(d))
    ax.errorbar(d.hi_metres, y, xerr=[d.hi_metres - d.hi_metres_lo, d.hi_metres_hi - d.hi_metres], fmt="o", color=BLUE, ms=3.5, lw=1, capsize=2)
    ax.set_yticks(y, [f"{label(t)} ({n:,})" for t, n in zip(d.event_subtype, d.runs)])
    ax.set_xlim(0, 20)
    ax.grid(axis="y", color="#dddddd", lw=0.4)
    ax.tick_params(axis="y", length=0)
    ax.set_xlabel("Metres above 20 km/h per run")
    save(fig, "cost")


def example():
    clips = json.loads(re.search(r"CLIPS=(\[.*?\]);", (ROOT / "app/index.html").read_text(encoding="utf8"))[1])
    c = next(k for k in clips if (k["type"], k["pick"]) == EXAMPLE)
    i0 = c["start"]
    i1 = i0 + 20  # t0 + 2 s at 10 frames per second
    xy = lambda i, p: c["pos"][i][p]  # noqa: E731
    fig, ax = plt.subplots(figsize=(WIDTH, 2.35))
    change = np.array(c["change"], float).reshape(GX.shape)
    lim = np.abs(change).max()
    ax.pcolormesh(GX, GY, change, cmap=LinearSegmentedColormap.from_list("d", [ORANGE, "#ffffff", BLUE]), vmin=-lim, vmax=lim, shading="nearest", rasterized=True, alpha=0.6)
    for p, att in enumerate(c["attack"]):
        if xy(i1, p) is None:
            continue
        ax.plot(*xy(i1, p), "o", ms=4, mfc=BLUE if att else ORANGE, mec="white", mew=0.4, zorder=3)
    for p, g in zip(c["swapped"], c["ghost"]):
        ax.plot([xy(i1, p)[0], g[0]], [xy(i1, p)[1], g[1]], color=INK, lw=0.6, zorder=3)
        ax.plot(*g, "s", ms=5, mfc="none", mec=INK, mew=0.8, zorder=4)
    r = c["runner"]
    path = np.array([xy(i, r) for i in range(i0, i1 + 1)])
    ax.plot(*path.T, color=BLUE, lw=1.2, zorder=3)
    ax.plot(*path[-1], "o", ms=7, mfc="none", mec=INK, mew=0.8, zorder=4)
    ax.plot(*c["ball"][i1], "o", ms=2.5, color=INK, zorder=5)
    ax.plot([-52.5, 52.5, 52.5, -52.5, -52.5], [-34, -34, 34, 34, -34], color=MUTED, lw=0.5)
    ax.plot([52.5, 36, 36, 52.5], [-20.16, -20.16, 20.16, 20.16], color=MUTED, lw=0.5)
    ax.axvline(0, color=MUTED, lw=0.5)
    pts = np.array([xy(i1, p) for p in range(len(c["attack"])) if xy(i1, p) is not None])
    ax.set_xlim(max(-53, np.sort(pts[:, 0])[1] - 4), 53)
    ax.set_ylim(-34.8, 34.8)
    ax.set_aspect("equal")
    ax.axis("off")
    print("example:", c["match"], c["type"], c["effect"], "largest change in control", lim, "points")
    save(fig, "example")


def effect():
    p = pd.read_csv(REPORTS / "phase3b_placebo.csv").query("half == 'all' and measure == 'effect_B'").set_index("kind")
    v = pd.read_csv(REPORTS / "phase3b_value.csv").query("case == 'not targeted (main)' and measure == 'effect_B'").set_index("contrast")
    rows = [("P1  Random moment", p.loc["P1 random window"], MUTED), ("P2  Same moment, other player", p.loc["P2 same window, other player"], MUTED),
            ("P3  Same player, 4 s earlier", p.loc["P3 same player 4 s before"], MUTED),
            ("Runs, paired with P3", v.loc["paired"], BLUE), ("All runs, minus mean P3", v.loc["all runs - P3"], BLUE)][::-1]
    fig, ax = plt.subplots(figsize=(WIDTH, 1.35))
    ax.axvline(0, color=INK, lw=0.5)
    for i, (_, r, c) in enumerate(rows):
        ax.errorbar(r["mean"], i, xerr=[[r["mean"] - r.lo], [r.hi - r["mean"]]], fmt="o", color=c, ms=3.5, lw=1, capsize=2)
    ax.axhline(1.5, color="#bbbbbb", lw=0.4, ls=":")
    ax.set_yticks(range(5), [r[0] for r in rows])
    ax.set_ylim(-0.5, 4.5)
    ax.tick_params(axis="y", length=0)
    ax.set_xlabel("Change in value for team-mates (points)")
    save(fig, "effect")


def cost_value():
    q = pd.read_csv(REPORTS / "phase3b_map.csv").query("by == 'event_subtype'").sort_values("hi_metres")
    fig, ax = plt.subplots(figsize=(WIDTH, 2.7))
    ax.axhline(0, color=INK, lw=0.5)
    ax.errorbar(q.hi_metres, q["mean"], yerr=[q["mean"] - q.lo, q.hi - q["mean"]], fmt="o", color=BLUE, ms=3.5, lw=1, capsize=2)
    below = {"run_ahead_of_the_ball", "pulling_wide", "dropping_off", "behind"}  # names sit at the interval ends, clear of the marks
    for r in q.itertuples():
        if r.group == "pulling_half_space":  # same cost as dropping off, so its interval ends are taken
            ax.annotate("Pulling\nhalf space", (r.hi_metres, r.mean), xytext=(-4, -8), textcoords="offset points", fontsize=7, ha="right", va="center")
            continue
        low = r.group in below
        ax.annotate(label(r.group).replace("ahead of", "ahead\nof").replace("Cross ", "Cross\n"), (r.hi_metres, r.lo if low else r.hi), xytext=({"underlap": -2, "pulling_wide": 9}.get(r.group, 0), -3 if low else 3),
                    textcoords="offset points", fontsize=7, ha="right" if r.group == "underlap" else "center", va="top" if low else "bottom")
    ax.set_xlim(-2, 15.5)
    ax.set_xticks(range(0, 16, 3))
    ax.set_ylim(-0.41, 0.38)
    ax.set(xlabel="Cost: metres above 20 km/h per run", ylabel="Value for team-mates (points)")
    save(fig, "cost_value")


if __name__ == "__main__":
    (ROOT / "report/figures").mkdir(exist_ok=True)
    cost(), example(), effect(), cost_value()

"""reports/figures/5_run.gif: the median overlap, played at real speed, then frozen with the ghosts. Reads only app/index.html."""
import json
import re

import matplotlib
import numpy as np

from offball.paths import REPORTS, ROOT
from offball.run_value import FPS, GX, GY, H

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.animation import FuncAnimation, PillowWriter  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402

BLUE, ORANGE, INK, MUTED = "#257de0", "#f47230", "#191919", "#888888"
EXAMPLE = ("overlap", "typical")  # closest to the median effect of its type, not a spectacular one
HOLD_FRAMES = 35

clips = json.loads(re.search(r"CLIPS=(\[.*?\]);", (ROOT / "app/index.html").read_text(encoding="utf8"))[1])
c = next(k for k in clips if (k["type"], k["pick"]) == EXAMPLE)
i0, i1 = c["start"], c["start"] + H
P = np.array([[p or [np.nan, np.nan] for p in frame] for frame in c["pos"]], float)
attack, run, swapped, ghost = np.array(c["attack"]), c["runner"], c["swapped"], np.array(c["ghost"])

plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "text.color": INK})
fig, ax = plt.subplots(figsize=(7.2, 5.1), dpi=100)
fig.subplots_adjust(0.01, 0.09, 0.99, 0.91)
ax.set_xlim(-6, 53.5)
ax.set_ylim(-13, 35)
ax.set_aspect("equal")
ax.axis("off")
ax.plot([-6, 52.5, 52.5], [34, 34, -34], color=MUTED, lw=1)
ax.plot([52.5, 36, 36, 52.5], [-20.16, -20.16, 20.16, 20.16], color=MUTED, lw=1)
ax.plot([52.5, 47, 47, 52.5], [-9.16, -9.16, 9.16, 9.16], color=MUTED, lw=1)
ax.plot([0, 0], [-13, 34], color=MUTED, lw=1)
change = np.array(c["change"], float).reshape(GX.shape)
lim = np.abs(change).max()
mesh = ax.pcolormesh(GX, GY, change, cmap=LinearSegmentedColormap.from_list("d", [ORANGE, "#ffffff", BLUE]), vmin=-lim, vmax=lim,
                     shading="nearest", alpha=0.55, zorder=0, visible=False)
trail, = ax.plot([], [], color=BLUE, lw=2, zorder=2)
dots = [ax.plot([], [], "o", ms=9, mfc=col, mec="white", mew=1, zorder=3)[0] for col in (BLUE, ORANGE)]
ring, = ax.plot([], [], "o", ms=15, mfc="none", mec=INK, mew=1.4, zorder=4)
ball, = ax.plot([], [], "o", ms=5, color=INK, zorder=5)
links = [ax.plot([P[i1, p, 0], g[0]], [P[i1, p, 1], g[1]], color=INK, lw=1, zorder=4, visible=False)[0] for p, g in zip(swapped, ghost)]
squares, = ax.plot(*ghost.T, "s", ms=10, mfc="none", mec=INK, mew=1.5, zorder=4, visible=False)
title = fig.text(0.02, 0.945, "", fontsize=11, weight="bold")
key = lambda m, col, face: Line2D([], [], marker=m, ls="", mec=col if face == "none" else "white", mfc=face, ms=8)  # noqa: E731
fig.legend([key("o", BLUE, BLUE), key("o", ORANGE, ORANGE), key("o", INK, "none"), key("o", INK, INK), key("s", INK, "none")],
           ["attack", "defence", "runner", "ball", "ghost of a near defender"], loc="lower left", ncol=5, frameon=False, bbox_to_anchor=(0, 0), handletextpad=0.1, columnspacing=1.2)


def draw(k):
    i, end = min(k, i1), k >= i1
    for d, side in zip(dots, (attack, ~attack)):
        d.set_data(*P[i, side].T)
    ring.set_data(*P[i, [run]].T)
    trail.set_data(*P[i0: max(i, i0) + 1, run].T)
    ball.set_data(*[[v] for v in c["ball"][i]])
    for a in (mesh, squares, *links):
        a.set_visible(end)
    t = (i - i0) / FPS
    title.set_text("After 2 s: space team-mates gained (blue) or lost (orange) against the forecast" if end
                   else f"{'Before the run' if t < 0 else 'Overlap, no pass targeted'}   {t:+.1f} s")


FuncAnimation(fig, draw, frames=i1 + HOLD_FRAMES).save(REPORTS / "figures/5_run.gif", writer=PillowWriter(fps=FPS))
print("5_run.gif", c["match"], c["effect"], (REPORTS / "figures/5_run.gif").stat().st_size // 1024, "kB")

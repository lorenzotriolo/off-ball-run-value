"""Figures of the README and the report, drawn only from the CSV files in reports/."""
import matplotlib
import pandas as pd

from offball.paths import REPORTS

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

BLUE, ORANGE, AQUA, INK, MUTED, GRID = "#257de0", "#f47230", "#00b894", "#191919", "#666666", "#e4e4e4"
OUT = REPORTS / "figures"
plt.rcParams.update({"font.size": 10, "font.family": "DejaVu Sans", "axes.edgecolor": GRID, "text.color": INK, "axes.labelcolor": MUTED,
                     "xtick.color": MUTED, "ytick.color": INK, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.titlelocation": "left", "axes.titleweight": "bold", "axes.titlesize": 11})


def save(fig, name):
    fig.savefig(OUT / f"{name}.png", dpi=160, bbox_inches="tight", metadata={"Software": None})
    plt.close(fig)


def label(s):
    return s.replace("_", " ").capitalize()


def cost():
    d = pd.read_csv(REPORTS / "phase3_run_cost.csv").sort_values("hi_metres")
    fig, ax = plt.subplots(figsize=(6.4, 3.7))
    y = range(len(d))
    ax.barh(y, d.hi_metres, color=BLUE, height=0.62)
    ax.errorbar(d.hi_metres, y, xerr=[d.hi_metres - d.hi_metres_lo, d.hi_metres_hi - d.hi_metres], fmt="none", ecolor=INK, lw=1)
    for i, r in enumerate(d.itertuples()):
        ax.text(r.hi_metres_hi + 0.3, i, f"{r.hi_metres:.1f}", va="center", fontsize=9)
    ax.set_yticks(y, d.event_subtype.map(label))
    ax.tick_params(length=0)
    ax.set(xlabel="Metres above 20 km/h per run (95% interval)", title="An overlap costs ten times as much as coming short")
    save(fig, "1_cost")


def ghost():
    d = pd.read_csv(REPORTS / "phase3_ghost_gate.csv").query("rows_used == 'detected'")
    fig, ax = plt.subplots(figsize=(6.4, 3.4))
    for m, c in (("constant velocity", ORANGE), ("damped velocity", AQUA), ("ghost", BLUE)):
        g = d[d.model == m]
        ax.plot(g.h_s, g.error_m, "o-", color=c, lw=2, ms=7)
        ax.text(3.07, g.error_m.iloc[-1], f"{label(m)}  {g.error_m.iloc[-1]:.1f} m", va="center", fontsize=9)
    ax.set_xticks([1, 2, 3])
    ax.set_xlim(0.9, 4.1)
    ax.set_ylim(0, 4.8)
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    ax.set(xlabel="Seconds ahead", ylabel="Mean error (m)", title="The ghost beats simple forecasts on unseen matches")
    save(fig, "2_ghost")


def effect():
    p = pd.read_csv(REPORTS / "phase3b_placebo.csv").query("half == 'all' and measure == 'effect_B'").set_index("kind")
    v = pd.read_csv(REPORTS / "phase3b_value.csv").query("case == 'not targeted (main)' and measure == 'effect_B'").set_index("contrast")
    rows = [("Placebo: random moment", p.loc["P1 random window"], MUTED), ("Placebo: same moment, other player", p.loc["P2 same window, other player"], MUTED),
            ("Placebo: same player 4 s earlier", p.loc["P3 same player 4 s before"], MUTED),
            ("Unserved runs, vs same player 4 s earlier", v.loc["paired"], BLUE), ("Unserved runs, all, vs mean placebo", v.loc["all runs - P3"], BLUE)]
    fig, ax = plt.subplots(figsize=(6.4, 2.7))
    ax.axvline(0, color=MUTED, lw=1)
    for i, (_, r, c) in enumerate(rows[::-1]):
        ax.plot([r.lo, r.hi], [i, i], color=c, lw=2)
        ax.plot(r["mean"], i, "o", color=c, ms=8)
        ax.text(0.105, i, f"{r['mean']:+.3f}", va="center", ha="right", fontsize=9)
    ax.set_yticks(range(5), [r[0] for r in rows[::-1]])
    ax.tick_params(length=0)
    ax.set_xlim(-0.08, 0.107)
    ax.set_ylim(-0.5, 4.5)
    ax.set(xlabel="Change in danger-weighted space of team-mates (points, 95% interval)", title="No measurable average gain; one placebo is off zero")
    ax.title.set_x(-0.75)
    save(fig, "3_effect")


def cost_value():
    q = pd.read_csv(REPORTS / "phase3b_map.csv").query("by == 'event_subtype'")
    fig, ax = plt.subplots(figsize=(6.4, 4.1))
    ax.axhline(0, color=MUTED, lw=1)
    ax.errorbar(q.hi_metres, q["mean"], yerr=[q["mean"] - q.lo, q.hi - q["mean"]], fmt="o", color=BLUE, ecolor="#9dc8f7", ms=8, lw=2)
    below = {"run_ahead_of_the_ball", "pulling_wide", "dropping_off", "behind"}  # names sit at the interval ends, clear of the marks
    for r in q.itertuples():
        if r.group == "pulling_half_space":  # same cost as dropping off, so its interval ends are taken
            ax.annotate("Pulling\nhalf space", (r.hi_metres, r.mean), xytext=(-6, -8), textcoords="offset points", fontsize=8.5, ha="right", va="center")
            continue
        low = r.group in below
        ax.annotate(label(r.group).replace("ahead of", "ahead\nof"), (r.hi_metres, r.lo if low else r.hi), xytext=(0, -3 if low else 3),
                    textcoords="offset points", fontsize=8.5, ha="right" if r.group == "underlap" else "center", va="top" if low else "bottom")
    ax.set_ylim(-0.39, 0.37)
    ax.set_xlim(-0.6, 16)
    ax.set(xlabel="Cost: metres above 20 km/h per run", ylabel="Value for team-mates\n(points, 99.5% interval)", title="Cost and value of runs that were not targeted")
    save(fig, "4_cost_value")


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    for f in (cost, ghost, effect, cost_value):
        f()
    print("figures:", *sorted(p.name for p in OUT.glob("*.png")))

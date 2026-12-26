"""Cost against value by run type, from reports/phase3b_map.csv. Needs matplotlib (not yet a project dependency)."""
from pathlib import Path

import matplotlib
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

REPORTS = Path(__file__).resolve().parents[1] / "reports"
q = pd.read_csv(REPORTS / "phase3b_map.csv").query("by == 'event_subtype'")
fig, ax = plt.subplots(figsize=(9, 5.5))
ax.axhline(0, color="#999", lw=1)
ax.errorbar(q.hi_metres, q["mean"], yerr=[q["mean"] - q.lo, q.hi - q["mean"]], fmt="o", color="#1f6fb4", ecolor="#9dbfdc", ms=7)
for x in q.itertuples():
    ax.annotate(x.group.replace("_", " "), (x.hi_metres, x.mean), xytext=(6, 5), textcoords="offset points", fontsize=9)
ax.set(xlabel="Cost: metres above 20 km/h per run",
       ylabel="Change in danger-weighted space of team-mates\n(percentage points, vs same players 4 s earlier)",
       title="Runs that were not targeted: cost and value (99.5% intervals)")
ax.spines[["top", "right"]].set_visible(False)
fig.savefig(REPORTS / "phase3b_map.png", dpi=130, bbox_inches="tight")

"""Post hoc: do the run types that differ from 0 survive a placebo matched on position (P1) and on the same player (P3)?"""
import pandas as pd

from offball.paths import PROCESSED, REPORTS
from phase3b_value import KEYS, contrast, load, paired

info = pd.read_parquet(PROCESSED / "run_cost.parquet")[[*KEYS, "event_subtype", "targeted"]]
info = info[~info.targeted.astype(bool)]
r, p = load("runs").merge(info, on=KEYS), load("placebo").merge(info, on=KEYS)
p1, p3 = (p[p.kind.str.startswith(k)] for k in ("P1", "P3"))
rows = []
for k, g in r.groupby("event_subtype"):
    a, b = p1[p1.event_subtype == k], p3[p3.event_subtype == k]
    for name, c in (("P1 of this type (should be 0)", contrast(a, None, "effect_B", 0.995)),
                    ("run - P1 matched on position", contrast(g, a, "effect_B", 0.995)),
                    ("run - same player 4 s earlier", contrast(paired(g, b), None, "effect_B", 0.95)),
                    ("run - P1, near defenders all detected", contrast(g[g.all_seen == True], a[a.all_seen == True], "effect_B", 0.995))):  # noqa: E712
        rows.append(dict(type=k, check=name) | c)
t = pd.DataFrame(rows)
t.round(4).to_csv(REPORTS / "phase3b_type_check.csv", index=False)
print(t.pivot(index="type", columns="check", values=["mean", "lo", "hi"]).round(2).swaplevel(axis=1).sort_index(axis=1)
      .stack(0, future_stack=True)[["mean", "lo", "hi"]].to_string())

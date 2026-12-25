"""Placebo gate. Version A or B is chosen on 10 matches and confirmed on the other 10. Real runs are not read."""
import json

import pandas as pd

from offball.boot import match_mean
from offball.paths import CONFIG, PROCESSED, REPORTS, match_ids

R = CONFIG["run_value"]
d = pd.read_parquet(PROCESSED / "effects_placebo.parquet")
dev = d.match_id.isin(sorted(match_ids())[:10])
rows = []
for half, k in (("dev", dev), ("confirm", ~dev), ("all", dev | ~dev)):
    for kind, g in d[k].groupby("kind"):
        for c in ("effect_A", "effect_B", "gap_x"):
            rows.append(dict(half=half, kind=kind, measure=c) | match_mean(g[c], g.match_id, R["n_bootstrap"], R["seed"]))
t = pd.DataFrame(rows)
t.round(5).to_csv(REPORTS / "phase3b_placebo.csv", index=False)
print(t.round(4).to_string(index=False))
size = t[(t.half == "dev") & t.measure.str.startswith("effect")].assign(size=lambda x: x["mean"].abs()).groupby("measure")["size"].max()
chosen = size.idxmin()[-1]
c = t[(t.half == "confirm") & (t.measure == f"effect_{chosen}")].set_index("kind")
ok = ((c.lo <= 0) & (c.hi >= 0)).to_dict()
(REPORTS / "phase3_gate_b.json").write_text(json.dumps(dict(version=chosen, contains_zero=ok), indent=1))
print("version chosen on dev:", chosen, "| confirm contains 0:", ok)
print("GATE 3b", "PASSED" if all(ok.values()) else "FAILED")

"""app/index.html: animated examples of runs that were not targeted. One self-contained file, no server needed.

Two runs per type, chosen by rule among runs whose near defenders are all detected and whose team keeps the ball:
the largest estimated effect, and the one closest to the median of its type.
"""
import json
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

from offball.paths import CONFIG, PROCESSED, RAW, ROOT
from offball.run_value import GX, H, Valuer

BEFORE, AFTER = 10, 10  # frames shown before t0 and after t0 + 2 s


def choose() -> pd.DataFrame:
    keys = ["match_id", "event_id"]
    info = pd.read_parquet(PROCESSED / "run_cost.parquet")[[*keys, "event_subtype", "targeted", "hi_metres", "metres", "peak_kmh"]]
    d = pd.read_parquet(PROCESSED / "effects_runs.parquet").merge(info, on=keys, validate="one_to_one")
    d = d[~d.targeted.astype(bool) & d.effect_B.notna() & (d.all_seen == True) & (d.kept_ball == True)]  # noqa: E712
    out = []
    for _, g in d.groupby("event_subtype"):
        out += [g.loc[g.effect_B.idxmax()].to_dict() | {"pick": "largest"},
                g.loc[(g.effect_B - g.effect_B.median()).abs().idxmin()].to_dict() | {"pick": "typical"}]
    return pd.DataFrame(out)


def clips(match_id: int, rows: pd.DataFrame) -> list[dict]:
    v = Valuer(match_id, np.load(PROCESSED / "danger.npy"))
    s, out = v.s, []
    j = json.loads((RAW / f"matches/{match_id}/{match_id}_match.json").read_text(encoding="utf8"))
    for r in rows.itertuples():
        t0, side = int(r.t0), v.s.poss[int(r.t0)]
        e = v.effect(t0, int(r.runner), scene=True)
        fr = np.arange(t0 - BEFORE, t0 + H + AFTER + 1)
        fr = fr[(fr >= 0) & (fr < s.n_frames)]
        P = v.pos[fr] * side
        on = np.flatnonzero(~np.isnan(P[..., 0]).all(0))
        num = lambda a: [None if np.isnan(x).any() else [round(float(x[0]), 1), round(float(x[1]), 1)] for x in a]  # noqa: E731
        ix = {int(p): i for i, p in enumerate(on)}
        out.append(dict(type=r.event_subtype, pick=r.pick, match=f"{j['home_team']['short_name']} - {j['away_team']['short_name']}",
                        effect=round(float(r.effect_B), 2), hi=round(r.hi_metres, 1), metres=round(r.metres, 1), peak=round(r.peak_kmh, 1),
                        start=int(np.flatnonzero(fr == t0)[0]), attack=[bool(s.sign[p] == side) for p in on], runner=ix[int(r.runner)],
                        swapped=[ix[int(p)] for p in e["swapped"]], ghost=num(e["ghost_end"]),
                        seen=[[int(s.arr["is_detected"][f, p] == 1) for p in on] for f in fr],
                        pos=[num(P[i, on]) for i in range(len(fr))], ball=num(s.ball[fr] * side),
                        change=[int(round(100 * c)) for c in e["change"]]))
    return out


if __name__ == "__main__":
    d = choose()
    d["order"] = range(len(d))
    with ProcessPoolExecutor(CONFIG["tracking"]["n_workers"]) as ex:
        jobs = [(ex.submit(clips, int(m), g), g.order) for m, g in d.groupby("match_id")]
        data = [c for _, c in sorted((o, c) for f, order in jobs for o, c in zip(order, f.result()))]
    grid = dict(nx=GX.shape[0], ny=GX.shape[1], cell=CONFIG["run_value"]["grid_m"])
    html = (ROOT / "app/template.html").read_text(encoding="utf8")
    assert html.count("/*DATA*/") == 1
    html = html.replace("/*DATA*/", f"const GRID={json.dumps(grid)},CLIPS={json.dumps(data, separators=(',', ':'))};")
    (ROOT / "app/index.html").write_text(html, encoding="utf8", newline="\n")
    print(f"app/index.html: {len(data)} runs, {len(html) / 1024:.0f} kB")

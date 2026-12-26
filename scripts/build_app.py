"""app/index.html: animated examples of runs that were not targeted. One self-contained file, no server needed.

Two runs per type, chosen by rule among runs whose near defenders are all detected and whose team keeps the ball:
the largest estimated effect, and the one closest to the median of its type.
"""
import json
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

from offball.ghost import ROLE_CODE
from offball.paths import CONFIG, PROCESSED, RAW, REPORTS, ROOT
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


# name in the app, unit, decimals, group, noise metric in reports/phase6_match_noise.csv
METRICS = [("Total distance", "m per 90", 0, "Volume", "total"), ("High-speed running", "m per 90", 0, "Volume", "hsr"),
           ("Sprint distance", "m per 90", 0, "Volume", "sprint"), ("High accelerations", "per 90", 1, "Bursts", "accel"),
           ("High decelerations", "per 90", 1, "Bursts", "decel"), ("Peak speed (PSV-99)", "km/h", 1, "Bursts", "psv99"),
           ("Pace, own team on the ball", "m per min", 0, "With the ball", "tip"),
           ("Fast running, own team on the ball", "m per 30 min of possession", 0, "With the ball", "hi_tip"),
           ("Pace, opponents on the ball", "m per min", 0, "Without the ball", "otip"),
           ("Fast running, opponents on the ball", "m per 30 min of their possession", 0, "Without the ball", "hi_otip")]


def profiles(min_matches: int) -> list[dict]:
    """Season averages, percentile inside the role and its 95% range (PLAN.md, Phase 6)."""
    p = pd.read_csv(RAW / "aggregates/aus1league_physicalaggregates_20242025.csv").query("count_match >= @min_matches").reset_index(drop=True)
    per90 = 90 / p.minutes_full_all
    v = pd.DataFrame(dict(total=p.total_distance_full_all * per90, hsr=p.hsr_distance_full_all * per90, sprint=p.sprint_distance_full_all * per90,
                          accel=p.highaccel_count_full_all * per90, decel=p.highdecel_count_full_all * per90, psv99=p.psv99,
                          tip=p.total_metersperminute_full_tip, hi_tip=p.hi_distance_full_tip / p.minutes_full_tip * 30,
                          otip=p.total_metersperminute_full_otip, hi_otip=p.hi_distance_full_otip / p.minutes_full_otip * 30))
    assert v.notna().all().all()
    cv = pd.read_csv(REPORTS / "phase6_match_noise.csv").set_index(["role", "metric"]).cv
    out = []
    for role, i in p.groupby("position_group").groups.items():
        for r in i:
            row = dict(role=role, name=p.player_short_name[r], team=p.team_name[r], n=int(p.count_match[r]), v=[], p=[], lo=[], hi=[])
            for *_, digits, _, m in METRICS:
                pool, x = v.loc[i, m].to_numpy(), v.loc[r, m]
                half = 1.96 * cv[role, m] * pool.mean() / np.sqrt(p.count_match[r])
                pct = lambda y: round(100 * ((pool < y).sum() + 0.5 * (pool == y).sum()) / len(pool))  # noqa: E731, B023
                row["v"].append(round(float(x), digits))
                row["p"].append(pct(x)), row["lo"].append(pct(x - half)), row["hi"].append(pct(x + half))
            out.append(row)
    return sorted(out, key=lambda r: r["name"].split(". ")[-1])


def sprints() -> dict:
    """Numbers of the sprint page, from reports/, and the map of sprint metres (attack towards +x)."""
    c = pd.read_csv(REPORTS / "phase6_sprint_context.csv").query("sample == 'all'")
    take = lambda name: {r.group: [round(r.share, 4), round(r.lo, 4), round(r.hi, 4)] for r in c[c.breakdown == name].itertuples()}  # noqa: E731
    f = pd.read_parquet(PROCESSED / "sprint_frames.parquet")
    run = f[(f.possession == "own team") & (f.run != "none")]
    served = run.groupby(["run", "targeted"]).metres.sum().unstack(fill_value=0) / run.metres.sum()
    ix = np.clip(((f.x + 52.5) // 5.25).astype(int), 0, 19)
    iy = np.clip(((f.y + 34) // 6.8).astype(int), 0, 9)
    maps = {}
    for side in ("own team", "opponents"):
        for name, code in [("All roles", None), *((k, v) for k, v in ROLE_CODE.items() if v < 5)]:
            k = (f.possession == side) & ((f.role == code) if code is not None else True)
            h = np.zeros((20, 10))
            np.add.at(h, (ix[k], iy[k]), f.metres[k])
            maps[f"{side}|{name}"] = [round(1000 * x / h.sum(), 1) for x in h.ravel()]
    m = pd.read_csv(REPORTS / "phase6_mirror.csv").set_index("sample")
    g = pd.read_csv(REPORTS / "phase6_matches.csv")
    return dict(n=int(f.sprint.nunique()), km=round(f.metres.sum() / 1000, 1), possession=take("possession"), role=take("own team in possession, by role"),
                phase=take("phase, own team"), time=take("phase, time"), purpose=take("purpose, own team"), served=take("served"),
                types={k: [round(r[True], 4), round(r[False], 4)] for k, r in served.iterrows()}, map=maps,
                runs={r.type: dict(per=r.per_team_match, hi=r.hi_metres, targeted=[r.targeted, r.targeted_lo, r.targeted_hi], received=[r.received, r.received_lo, r.received_hi])
                      for r in pd.read_csv(REPORTS / "phase6_run_types.csv").merge(
                          pd.read_csv(REPORTS / "phase3_run_cost.csv")[["event_subtype", "hi_metres"]], left_on="type", right_on="event_subtype", validate="1:1").itertuples()},
                mirror={k: [round(x, 4) for x in m.loc[k, ["nearest", "control", "difference", "lo", "hi"]]] for k in m.index},
                matches=[[r.quantity, r.n, r.value, r.lo, r.hi] for r in g.itertuples()])


if __name__ == "__main__":
    d = choose()
    d["order"] = range(len(d))
    with ProcessPoolExecutor(CONFIG["tracking"]["n_workers"]) as ex:
        jobs = [(ex.submit(clips, int(m), g), g.order) for m, g in d.groupby("match_id")]
        data = [c for _, c in sorted((o, c) for f, order in jobs for o, c in zip(order, f.result()))]
    grid = dict(nx=GX.shape[0], ny=GX.shape[1], cell=CONFIG["run_value"]["grid_m"])
    html = (ROOT / "app/template.html").read_text(encoding="utf8")
    assert html.count("/*DATA*/") == 1
    html = html.replace("/*DATA*/", f"const GRID={json.dumps(grid)},CLIPS={json.dumps(data, separators=(',', ':'))};"  # paper_figures.py and readme_animation.py read CLIPS=[...];
                        f"const METRICS={json.dumps([m[:4] for m in METRICS])},PLAYERS={json.dumps(profiles(CONFIG['profiles']['app_min_matches']), separators=(',', ':'), ensure_ascii=False)},"
                        f"SPRINTS={json.dumps(sprints(), separators=(',', ':'))};")
    (ROOT / "app/index.html").write_text(html, encoding="utf8", newline="\n")
    print(f"app/index.html: {len(data)} runs, {len(html) / 1024:.0f} kB")

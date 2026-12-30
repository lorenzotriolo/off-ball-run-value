"""Data for the app, read from reports/ and the processed files. No analysis happens here."""
import numpy as np
import pandas as pd

from offball.ghost import ROLE_CODE
from offball.paths import CONFIG, PROCESSED, RAW, REPORTS
from offball.teams import RUNS, league_table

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
                runs={r.type: dict(per=r.per_team_match, hi=r.hi_metres, full=r.hi_metres_full, targeted=[r.targeted, r.targeted_lo, r.targeted_hi], received=[r.received, r.received_lo, r.received_hi])
                      for r in pd.read_csv(REPORTS / "phase6_run_types.csv").merge(
                          pd.read_csv(REPORTS / "phase3_run_cost.csv")[["event_subtype", "hi_metres", "hi_metres_full"]], left_on="type", right_on="event_subtype", validate="1:1").itertuples()},
                mirror={k: [round(x, 4) for x in m.loc[k, ["nearest", "control", "difference", "lo", "hi", "control_slow"]]] for k in m.index},
                matches=[[r.quantity, r.n, r.value, r.lo, r.hi] for r in g.itertuples()])


# key in reports/phase7_teams.csv, name, unit, decimals, label on the round charts (None: not shown there)
TEAM_METRICS = [("total", "Total distance", "m per player per 90", 0, "Total distance"), ("hsr", "High-speed running", "m per player per 90", 0, "High-speed running"),
                ("sprint", "Sprint distance", "m per player per 90", 0, "Sprint distance"), ("accel", "High accelerations", "per player per 90", 1, "High accel."),
                ("decel", "High decelerations", "per player per 90", 1, "High decel."), ("runs", "Off-ball runs", "per 30 min with the ball", 0, "Off-ball runs"),
                ("tip", "Pace, own team on the ball", "m per min", 0, "Pace|with ball"),
                ("hi_tip", "Fast running, own team on the ball", "m per player per 30 min", 0, "Fast running|with ball"),
                ("otip", "Pace, opponents on the ball", "m per min", 0, "Pace|without ball"),
                ("hi_otip", "Fast running, opponents on the ball", "m per player per 30 min", 0, "Fast running|without ball"),
                ("possession", "Share of possession", "%", 0, None), ("sprint_tip", "Sprint metres with own team on the ball", "%", 0, None),
                ("targeted", "Runs that a pass is aimed at", "%", 0, None), *((k, k, "per 30 min with the ball", 1, None) for k in RUNS)]


def teams() -> dict:
    """Team values with interval and rank, league position and points, and the link of three metrics with points."""
    d = pd.read_csv(REPORTS / "phase7_teams.csv").set_index(["team_name", "metric"])
    t = league_table()
    keys = [m[0] for m in TEAM_METRICS]
    out = []
    for pos, r in enumerate(t.itertuples(), 1):
        g = d.loc[r.team_name].loc[keys]
        out.append(dict(name=r.short, full=r.team_name, pos=pos, points=r.points, record=[r.won, r.drawn, r.lost], matches=round(float(g.matches.iloc[0]), 1),
                        v=g.value.round(3).tolist(), lo=g.lo.round(3).tolist(), hi=g.hi.round(3).tolist(),
                        rank=g["rank"].tolist(), best=g.rank_best.tolist(), worst=g.rank_worst.tolist()))
    checks = pd.read_csv(REPORTS / "phase7_team_checks.csv").set_index("metric").spearman_role_adjusted
    return dict(metrics=[list(m) for m in TEAM_METRICS], teams=out, role_sensitive=[k for k in keys if checks[k] < 0.8],
                points=pd.read_csv(REPORTS / "phase7_points.csv").to_dict("records"))


def method() -> dict:
    """Numbers quoted on the landing, Research and Method pages."""
    read = lambda name: pd.read_csv(REPORTS / f"{name}.csv")  # noqa: E731
    ci = lambda r: [float(r["mean"]), float(r.lo), float(r.hi)]  # noqa: E731
    share = read("phase3_unserved_hi_share").set_index(read("phase3_unserved_hi_share").columns[0])
    p = read("phase3b_placebo").query("half == 'all' and measure == 'effect_B'")
    v = read("phase3b_value").query("case == 'not targeted (main)' and measure == 'effect_B'").set_index("contrast")
    c = read("phase5_positive_control").query("design == 'paired'")
    g = read("phase3_ghost_gate").query("rows_used == 'detected'")
    k = read("phase3_pitch_control").query("subset in ['all', 'xPass available']").set_index(["subset", "model"]).log_loss
    cost = read("phase3_run_cost")
    e = read("phase5c_gate")
    return dict(
        cost={r.event_subtype: [r.hi_metres, r.hi_metres_lo, r.hi_metres_hi, r.metres, r.peak_kmh, r.hi_metres_full] for r in cost.itertuples()}, runs=int(cost.runs.sum()),
        unserved=share.loc["targeted", ["share_not", "lo", "hi", "share_of_runs", "share_not_full", "added_metres"]].tolist(),
        shift={r.measure: [r.mean, r.lo, r.hi, int(r.matches_positive)] for r in read("phase8_defender_shift").query("group == 'not targeted' and contrast == 'paired'").itertuples()}, unreceived=share.loc["received", ["share_not", "lo", "hi", "share_of_runs"]].tolist(),
        placebo=[[r.kind, *ci(p.loc[r.Index]), r.n] for r in p.itertuples()],
        value={k_: [*ci(r), int(r.n)] for k_, r in v.iterrows()},
        control=[[r["shift"], None if pd.isna(r.metres) else r.metres, r.response, r.lo, r.hi, r.needed] for _, r in c.iterrows()],
        ghost=[[r.h_s, r.model, r.error_m] for r in g.itertuples() if pd.notna(r.error_m)],
        logloss={f"{a}|{b}": x for (a, b), x in k.items()},
        gate5c=[[r.weights, r.test, None if pd.isna(r.metres) else r.metres, r.value, r.lo, r.hi, None if pd.isna(r.needed) else r.needed, bool(r.ok)] for r in e.itertuples()])


def lab() -> dict:
    """Parameters and danger weights for the pitch control demo."""
    w = np.load(PROCESSED / "danger.npy")
    r = CONFIG["run_value"]
    return dict(r=r["reaction_s"], u=r["max_speed_ms"], beta=r["beta"], ball=r["ball_speed_ms"], w=[round(float(x), 6) for x in 1000 * w / w.sum()])

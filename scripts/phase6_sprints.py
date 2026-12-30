"""When, where and for what do players sprint? And does the nearest opponent run too? Plan: PLAN.md, Phase 6."""
import json
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

from offball.events import paint
from offball.ghost import ROLE_CODE, MatchState
from offball.paths import CONFIG, PROCESSED, RAW, REPORTS, match_ids

C, FPS = CONFIG["sprints"], CONFIG["tracking"]["fps"]
HSR, SPRINT = (CONFIG["thresholds_kmh"][k] / 3.6 for k in ("hsr", "sprint"))
ROLES = {v: k for k, v in ROLE_CODE.items()}
JOG = CONFIG["thresholds_kmh"]["running"] / 3.6


def episodes(fast: np.ndarray) -> list[tuple[int, int]]:
    """Runs of True at least min_frames long, as (first, last) frame."""
    e = np.flatnonzero(np.diff(np.r_[0, fast.astype(int), 0]))
    return [(a, b - 1) for a, b in zip(e[::2], e[1::2]) if b - a >= C["min_frames"]]


def one_match(match_id: int) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    s = MatchState(match_id)
    n, k = s.n_frames, len(s.ids)
    bad = np.zeros((n, k), bool)
    t = pd.read_parquet(PROCESSED / f"tracking/{match_id}.parquet", columns=["player_id", "frame", "implausible"])
    bad[t.frame, np.searchsorted(s.ids, t.player_id)] = t.implausible
    speed = np.where(bad, np.nan, s.arr["speed"])
    x, y, seen = s.arr["x"], s.arr["y"], s.arr["is_detected"] == 1

    ph = pd.read_csv(RAW / f"matches/{match_id}/{match_id}_phases_of_play.csv")
    names = np.array(["no phase", *sorted(ph.team_in_possession_phase_type.unique())])
    phase = names[paint(n, [(ph.frame_start, ph.frame_end, np.searchsorted(names[1:], ph.team_in_possession_phase_type) + 1)])]
    runs = pd.read_parquet(PROCESSED / "run_cost.parquet").query("match_id == @match_id")
    runs = runs[runs.player_id.isin(s.ids)].reset_index(drop=True)
    inside = np.full((n, k), -1)
    for r in runs.itertuples():
        first = int(r.onset) if np.isfinite(r.onset) else int(r.frame_start)
        inside[first: int(r.frame_end) + 1, np.searchsorted(s.ids, r.player_id)] = r.Index

    rng, rng_any = np.random.default_rng([C["seed"], match_id]), np.random.default_rng([C["seed"], match_id, 8])
    frames, pairs = [], []
    for p in np.flatnonzero(~s.keeper):
        for a, b in episodes(np.nan_to_num(speed[:, p]) >= SPRINT):
            f = np.arange(a, b + 1)
            run = inside[f, p]
            side = np.where(s.poss[f] == 0, "nobody", np.where(s.poss[f] == s.sign[p], "own team", "opponents"))
            frames.append(pd.DataFrame(dict(sprint=f"{match_id}-{p}-{a}", player=p, role=s.role[p], metres=speed[f, p] / FPS, possession=side,
                                            phase=phase[f], x=x[f, p] * s.sign[p], y=y[f, p] * s.sign[p], seen=seen[f, p].mean() >= C["min_seen"],
                                            on_ball=s.carrier[f] == p, run=np.where(run >= 0, runs.event_subtype.to_numpy()[run], "none"),
                                            targeted=np.where(run >= 0, runs.targeted.astype(bool).to_numpy()[run], False))))
            w = slice(a, min(b + 1 + FPS, n))  # one second after the end included
            top = lambda q: np.nanmax(speed[w, q]) if np.isfinite(speed[w, q]).any() else np.nan  # noqa: E731, B023
            foe = np.flatnonzero((s.sign == -s.sign[p]) & ~s.keeper & np.isfinite(x[a]))
            everyone = [q for q in np.flatnonzero((s.sign == s.sign[p]) & ~s.keeper & np.isfinite(x[a])) if q != p]
            mates = [q for q in everyone if top(q) < JOG]
            if len(foe) < 2 or not mates:
                continue
            dist = lambda c: np.hypot(x[a, foe] - x[a, c], y[a, foe] - y[a, c])  # noqa: E731, B023
            i = int(np.argmin(dist(p)))
            beside = lambda q: np.where(np.arange(len(foe)) == i, np.inf, dist(q))  # noqa: E731, B023
            slow, other = beside(rng.choice(mates)), beside(rng_any.choice(everyone))  # Phase 6 control, Phase 8c control
            j = int(np.argmin(other))
            pairs.append(dict(possession=side[0], near=top(foe[i]), control=top(foe[j]), slow=top(foe[int(np.argmin(slow))]), near_m=dist(p)[i], control_m=other[j],
                              seen=bool(seen[a, foe[i]] and seen[a, foe[j]] and seen[f, p].mean() >= C["min_seen"])))
    # physical output per appearance, to estimate how much a player varies from match to match
    acc = pd.read_parquet(PROCESSED / f"tracking/{match_id}.parquet", columns=["player_id", "frame", "acc", "implausible"])
    A = np.full((n, k), np.nan)
    A[acc.frame, np.searchsorted(s.ids, acc.player_id)] = acc.acc.where(~acc.implausible)
    out = []
    for p in np.flatnonzero(~s.keeper):
        v, own, opp = np.nan_to_num(speed[:, p]), s.poss == s.sign[p], s.poss == -s.sign[p]
        ok = np.isfinite(speed[:, p])
        band = lambda lo, hi, m=True: (v * ((v >= lo) & (v < hi) & m)).sum() / FPS  # noqa: E731, B023
        out.append(dict(player_id=s.ids[p], total=v[ok].mean() * 60, tip=v[ok & own].mean() * 60, otip=v[ok & opp].mean() * 60,
                        hsr=band(HSR, SPRINT), sprint=band(SPRINT, 99), hi_tip=band(HSR, 99, own) / own.sum(), hi_otip=band(HSR, 99, opp) / opp.sum(),
                        accel=len(brief(np.nan_to_num(A[:, p]) > 3)), decel=len(brief(np.nan_to_num(A[:, p]) < -3)), psv99=np.quantile(v[ok], 0.999) * 3.6))
    j = json.loads((RAW / f"matches/{match_id}/{match_id}_match.json").read_text(encoding="utf8"))
    fr = pd.concat(frames, ignore_index=True)
    home = fr.player.map(lambda p: s.sign[p] == 1)
    watched = np.isfinite(x).sum(1) >= 20
    minutes = watched.sum() / FPS / 60
    time = {k: float(((phase == k) & watched).sum()) for k in np.unique(phase)}
    res = dict(match_id=match_id, minutes=minutes, time=time, home_sprint=fr.metres[home].sum(), away_sprint=fr.metres[~home].sum(),
               goal_difference=j["home_team_score"] - j["away_team_score"])
    return fr.assign(match_id=match_id), pd.DataFrame(pairs).assign(match_id=match_id), pd.DataFrame(out).assign(match_id=match_id), res


def brief(on: np.ndarray) -> list:
    e = np.flatnonzero(np.diff(np.r_[0, on.astype(int), 0]))
    return [1 for a, b in zip(e[::2], e[1::2]) if b - a >= C["accel_min_frames"]]


IDS = np.array(sorted(match_ids()))
PICK = np.random.default_rng(C["seed"]).integers(0, len(IDS), (C["n_bootstrap"], len(IDS)))


def ratio(num: pd.Series, den: pd.Series, match: pd.Series) -> dict:
    a, b = (v.groupby(match).sum().reindex(IDS, fill_value=0).to_numpy(float) for v in (num, den))
    lo, hi = np.quantile(a[PICK].sum(1) / b[PICK].sum(1), [0.025, 0.975])
    return dict(share=a.sum() / b.sum(), lo=lo, hi=hi)


if __name__ == "__main__":
    with ProcessPoolExecutor(CONFIG["tracking"]["n_workers"]) as ex:
        res = list(ex.map(one_match, match_ids()))
    f, pairs, app = (pd.concat([r[i] for r in res], ignore_index=True) for i in range(3))
    games = pd.DataFrame([r[3] for r in res])
    f.to_parquet(PROCESSED / "sprint_frames.parquet", index=False)
    app.to_parquet(PROCESSED / "appearance_physical.parquet", index=False)

    f["third"] = pd.cut(f.x, [-np.inf, -17.5, 17.5, np.inf], labels=["own third", "middle third", "final third"]).astype(str)
    f["purpose"] = np.select([f.possession != "own team", f.run != "none", f.on_ball], ["out", "logged run", "with the ball"], "other, own team in possession")
    f["served"] = np.where(f.targeted, "targeted", "not targeted")
    rows = []
    for sample, d in (("all", f), ("seen by the camera", f[f.seen])):
        own = d[d.possession == "own team"]
        opp = d[d.possession == "opponents"]
        run = own[own.run != "none"]
        ball = d[d.possession != "nobody"]
        for role, g in ball.groupby("role"):
            rows.append(dict(sample=sample, breakdown="own team in possession, by role", group=ROLES[role]) | ratio(g.metres.where(g.possession == "own team", 0), g.metres, g.match_id))
        for what, base, col in (("possession", d, "possession"), ("third, own team", own, "third"), ("third, opponents", opp, "third"),
                                ("phase, own team", own, "phase"), ("phase, opponents", opp, "phase"), ("purpose, own team", own, "purpose"),
                                ("run type", run, "run"), ("served", run, "served")):
            for key in sorted(base[col].unique()):
                rows.append(dict(sample=sample, breakdown=what, group=key) | ratio(base.metres.where(base[col] == key, 0), base.metres, base.match_id))
    time = pd.DataFrame([(g, k, v) for g, d in zip(games.match_id, games.time) for k, v in d.items() if k != "no phase"], columns=["match_id", "phase", "frames"])
    for key in sorted(time.phase.unique()):
        rows.append(dict(sample="all", breakdown="phase, time", group=key) | ratio(time.frames.where(time.phase == key, 0), time.frames, time.match_id))
    t = pd.DataFrame(rows)
    t.round(4).to_csv(REPORTS / "phase6_sprint_context.csv", index=False)

    d = pd.read_parquet(PROCESSED / "run_cost.parquet")
    d["one"] = 1.0
    kinds = []
    for k, g in d.groupby("event_subtype"):
        aim, got = (ratio(g[c].astype(float), g.one, g.match_id) for c in ("targeted", "received"))
        kinds.append(dict(type=k, runs=len(g), per_team_match=len(g) / 40, targeted=aim["share"], targeted_lo=aim["lo"],
                          targeted_hi=aim["hi"], received=got["share"], received_lo=got["lo"], received_hi=got["hi"]))
    pd.DataFrame(kinds).round(4).to_csv(REPORTS / "phase6_run_types.csv", index=False)

    pairs["both"] = (pairs.near >= HSR).astype(float)
    pairs["control_runs"] = (pairs.control >= HSR).astype(float)
    pairs["slow_runs"] = (pairs.slow >= HSR).astype(float)
    ok = pairs.dropna(subset=["near", "control", "slow"])
    rows = []
    for sample, d in (("all", ok), ("seen by the camera", ok[ok.seen]), ("own team in possession", ok[ok.possession == "own team"]),
                      ("opponents in possession", ok[ok.possession == "opponents"]), ("nearest opponent within 5 m", ok[ok.near_m <= 5])):
        one = pd.Series(1.0, d.index)
        diff, extreme = ratio(d.both - d.control_runs, one, d.match_id), ratio(d.both - d.slow_runs, one, d.match_id)
        rows.append(dict(sample=sample, sprints=len(d), nearest=d.both.mean(), control=d.control_runs.mean(), difference=diff["share"], lo=diff["lo"], hi=diff["hi"],
                         control_slow=d.slow_runs.mean(), difference_slow=extreme["share"], lo_slow=extreme["lo"], hi_slow=extreme["hi"], nearest_m=d.near_m.median(), control_m=d.control_m.median()))
    h6 = pd.DataFrame(rows)
    h6.round(4).to_csv(REPORTS / "phase6_mirror.csv", index=False)

    for side in ("home", "away"):  # metres per 90 observed minutes: gaps in the footage hit both teams at once
        games[f"{side}_sprint"] *= 90 / games.minutes
    r = np.corrcoef(games.home_sprint, games.away_sprint)[0, 1]
    boot = [np.corrcoef(games.home_sprint.to_numpy()[i], games.away_sprint.to_numpy()[i])[0, 1] for i in PICK]
    won = games[games.goal_difference != 0]
    gap = np.sign(won.goal_difference) * (won.home_sprint - won.away_sprint)
    g = np.random.default_rng(C["seed"]).choice(gap, (C["n_bootstrap"], len(gap))).mean(1)
    m = pd.DataFrame([dict(quantity="home and away sprint metres per 90 observed minutes, r", n=len(games), value=r, lo=np.quantile(boot, 0.025), hi=np.quantile(boot, 0.975)),
                      dict(quantity="winner minus loser, sprint metres per 90 observed minutes", n=len(won), value=gap.mean(), lo=np.quantile(g, 0.025), hi=np.quantile(g, 0.975))])
    m.round(3).to_csv(REPORTS / "phase6_matches.csv", index=False)

    a = app.merge(pd.read_parquet(PROCESSED / "match_metrics.parquet")[["player_id", "match_id", "position_group", "minutes"]], on=["player_id", "match_id"], validate="1:1")
    for c in ("hsr", "sprint", "accel", "decel"):
        a[c] = a[c] / a.minutes * 90
    cv = []
    for role, g in a.groupby("position_group"):
        for c in ("total", "tip", "otip", "hsr", "sprint", "hi_tip", "hi_otip", "accel", "decel", "psv99"):
            n = g.groupby("player_id")[c].transform("size")
            d = (g[c] - g.groupby("player_id")[c].transform("mean"))[n > 1]
            df = int((n > 1).sum() - g.player_id[n > 1].nunique())
            cv.append(dict(role=role, metric=c, cv=np.sqrt((d ** 2).sum() / df) / g[c].mean(), df=df, mean=g[c].mean()))
    cv = pd.DataFrame(cv)
    cv.round(4).to_csv(REPORTS / "phase6_match_noise.csv", index=False)
    print(f"{f.sprint.nunique()} sprints, {f.metres.sum() / 1000:.1f} km")
    print(t[t["sample"] == "all"].drop(columns="sample").round(3).to_string(index=False))
    print(h6.round(3).to_string(index=False)); print(m.round(2).to_string(index=False))
    print(cv.pivot(index="metric", columns="role", values="cv").round(2).to_string())
    print(cv.groupby("metric")["mean"].mean().round(1).to_dict())

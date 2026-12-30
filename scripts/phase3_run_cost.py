"""Physical cost of every logged off-ball run, from the onset of the acceleration to the end of the run."""
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

from offball.events import load_events, possession
from offball.paths import CONFIG, PROCESSED, REPORTS, match_ids

FPS, R = CONFIG["tracking"]["fps"], CONFIG["runs"]
HSR, SPRINT = (CONFIG["thresholds_kmh"][k] / 3.6 for k in ("hsr", "sprint"))
COLS = ["player_id", "team_id", "player_position", "event_subtype", "frame_start", "frame_end", "targeted", "received",
        "team_in_possession_phase_type", "game_state", "xthreat", "xpass_completion", "x_start", "y_start",
        "associated_player_possession_event_id"]
COST = ["duration_s", "metres", "hi_metres", "hi_metres_full", "sprint_metres", "peak_kmh", "peak_acc"]


def find_onset(speed: pd.Series, tolerance_ms: float) -> int:
    """Walk back from the logged start while speed keeps falling; stop once it rises above the minimum
    found so far by more than the tolerance. Returns the frame of that minimum."""
    best, frame = np.inf, int(speed.index[-1])
    for f, v in zip(speed.index[::-1], speed.to_numpy()[::-1]):
        if v < best:
            best, frame = v, int(f)
        elif v > best + tolerance_ms:
            break
    return frame


def tail(g: pd.DataFrame, end: int, stop: float) -> pd.Series:
    """Speeds after the logged end while the player stays above HSR: no gap crossed, cut at frame `stop`. Plan: PLAN.md, Phase 8a."""
    if end not in g.index or g.speed.at[end] < HSR:
        return pd.Series(dtype=float)
    a = g.loc[end + 1:]
    a = a[(a.segment == g.segment.at[end]) & (a.index < stop)].speed
    return a[(a >= HSR).cummin()]


def one_match(match_id: int) -> pd.DataFrame:
    e = load_events(match_id, COLS)
    runs = e[e.event_type == "off_ball_run"].reset_index(drop=True)
    t = pd.read_parquet(PROCESSED / f"tracking/{match_id}.parquet",
                        columns=["player_id", "frame", "segment", "speed", "acc", "implausible", "is_detected"])
    by = {k: g.set_index("frame") for k, g in t[t.player_id.isin(runs.player_id)].groupby("player_id")}
    players = pd.read_parquet(PROCESSED / "players.parquet").query("match_id == @match_id")
    home = players.loc[players.is_home, "team_id"].iloc[0]
    side, _ = possession(match_id, int(t.frame.max()) + 1, home)
    out = []
    for r in runs.itertuples():
        if r.player_id not in by:  # in the events but absent from this match's tracking: no cost
            out.append({})
            continue
        g = by[r.player_id].loc[r.frame_start - R["onset_search_frames"]: r.frame_end]
        if r.frame_start not in g.index:
            out.append({})
            continue
        g = g[g.segment == g.segment.at[r.frame_start]]  # never search across a gap
        if g.speed.isna().any():  # segment shorter than the smoothing window
            out.append({})
            continue
        onset = find_onset(g.speed.loc[: r.frame_start], R["onset_tolerance_ms"])
        w = g.loc[onset:]
        ok = w[~w.implausible]
        out.append(dict(onset=int(onset), duration_s=(w.index[-1] - onset) / FPS, metres=w.speed.sum() / FPS,
                        hi_metres=w.speed[w.speed >= HSR].sum() / FPS,
                        sprint_metres=w.speed[w.speed >= SPRINT].sum() / FPS, peak_kmh=ok.speed.max() * 3.6,
                        peak_acc=ok.acc.max(), detected=w.is_detected.mean(),
                        complete=bool(w.index[-1] == r.frame_end)))
    d = pd.concat([runs, pd.DataFrame(out)], axis=1)
    first = d.onset.fillna(d.frame_start)
    d["stop"] = first[d.sort_values("frame_start").index].groupby(d.player_id).shift(-1).fillna(np.inf)  # onset of the player's next run
    d["hi_metres_full"], d["tail_own_ball"] = d.hi_metres, 0.0
    for r in d[d.complete == True].itertuples():  # noqa: E712
        rest = tail(by[r.player_id], int(r.frame_end), r.stop)
        ours = side[rest.index.to_numpy(int)] == (1 if r.team_id == home else -1)
        d.loc[r.Index, ["hi_metres_full", "tail_own_ball"]] = [r.hi_metres + rest.sum() / FPS, rest[ours].sum() / FPS]
    return d.drop(columns="stop")


def summary(d: pd.DataFrame, by: str, rng: np.random.Generator, reps: int) -> pd.DataFrame:
    """Means by group; interval from resampling matches."""
    g = d.groupby([by, "match_id"])[COST].agg("sum")
    n = d.groupby([by, "match_id"]).size()
    ids = d.match_id.unique()
    rows = []
    pick = rng.integers(0, len(ids), (reps, len(ids)))
    for k in d[by].unique():
        S = g.loc[k].reindex(ids, fill_value=0).to_numpy()
        N = n.loc[k].reindex(ids, fill_value=0).to_numpy()
        boot = S[pick].sum(1) / N[pick].sum(1)[:, None]
        lo, hi = np.quantile(boot, [0.025, 0.975], axis=0)
        rows.append({by: k, "runs": int(N.sum())} | {
            f"{c}{s}": v[i] for i, c in enumerate(COST) for s, v in (("", S.sum(0) / N.sum()), ("_lo", lo), ("_hi", hi))})
    return pd.DataFrame(rows).sort_values("hi_metres", ascending=False)


if __name__ == "__main__":
    with ProcessPoolExecutor(CONFIG["tracking"]["n_workers"]) as ex:
        d = pd.concat(ex.map(one_match, match_ids()), ignore_index=True)
    d.to_parquet(PROCESSED / "run_cost.parquet", index=False)
    good = d.dropna(subset=["onset", "peak_kmh"])
    print(f"runs {len(d)}, with cost {len(good)}, cut by a gap {(~good.complete.astype(bool)).sum()}, "
          f"onset before logged start (s): {((good.frame_start - good.onset) / 10).median():.1f}, "
          f"at the 2 s limit {((good.frame_start - good.onset) == R['onset_search_frames']).mean():.2f}")
    rng = np.random.default_rng(CONFIG["pitch_control"]["seed"])
    s = summary(good, "event_subtype", rng, 2000)
    s.round(3).to_csv(REPORTS / "phase3_run_cost.csv", index=False)
    seen = summary(good[good.detected >= R["min_detected_share"]], "event_subtype", rng, 2000)
    s["hi_metres_detected"] = s.event_subtype.map(seen.set_index("event_subtype").hi_metres)
    s["hi_95ci"] = s.hi_metres_lo.round(1).astype(str) + "-" + s.hi_metres_hi.round(1).astype(str)
    print(s[["event_subtype", "runs", "duration_s", "metres", "hi_metres", "hi_95ci", "hi_metres_detected",
             "hi_metres_full", "hi_metres_full_lo", "hi_metres_full_hi", "sprint_metres", "peak_kmh", "peak_acc"]].round(1).to_string(index=False))
    t = good.assign(targeted=good.targeted.astype(bool)).groupby("targeted")[COST].mean()
    print(t.round(2).to_string())
    ids = np.sort(good.match_id.unique())
    pick = rng.integers(0, len(ids), (4000, len(ids)))
    total = good.groupby("match_id").hi_metres.sum().reindex(ids).to_numpy()
    rows = {}
    for c in ("targeted", "received"):
        part = good[~good[c].astype(bool)].groupby("match_id").hi_metres.sum().reindex(ids).to_numpy()
        rows[c] = [part.sum() / total.sum(), *np.quantile(part[pick].sum(1) / total[pick].sum(1), [0.025, 0.975])]
    share = pd.DataFrame(rows, index=["share_not", "lo", "hi"]).T
    share["share_of_runs"] = [(~good[c].astype(bool)).mean() for c in share.index]
    share["hi_metres_if_not"] = [good.hi_metres[~good[c].astype(bool)].mean() for c in share.index]
    share["hi_metres_if_yes"] = [good.hi_metres[good[c].astype(bool)].mean() for c in share.index]
    full = good.groupby("match_id").hi_metres_full.sum().reindex(ids).to_numpy()
    for c in share.index:
        part = good[~good[c].astype(bool)].groupby("match_id").hi_metres_full.sum().reindex(ids).to_numpy()
        share.loc[c, ["share_not_full", "lo_full", "hi_full"]] = [part.sum() / full.sum(), *np.quantile(part[pick].sum(1) / full[pick].sum(1), [0.025, 0.975])]
    share["added_metres"] = full.sum() / total.sum() - 1
    share["added_with_own_ball"] = good.tail_own_ball.sum() / (full.sum() - total.sum())
    share.round(4).to_csv(REPORTS / "phase3_unserved_hi_share.csv")
    print("share of high-intensity run metres that were not ...")
    print(share.round(3).to_string())

"""Physical cost of every logged off-ball run, from the onset of the acceleration to the end of the run."""
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

from offball.events import load_events
from offball.paths import CONFIG, PROCESSED, REPORTS, match_ids

FPS, R = CONFIG["tracking"]["fps"], CONFIG["runs"]
HSR, SPRINT = (CONFIG["thresholds_kmh"][k] / 3.6 for k in ("hsr", "sprint"))
COLS = ["player_id", "team_id", "player_position", "event_subtype", "frame_start", "frame_end", "targeted", "received",
        "team_in_possession_phase_type", "game_state", "xthreat", "xpass_completion", "x_start", "y_start",
        "associated_player_possession_event_id"]
COST = ["duration_s", "metres", "hi_metres", "sprint_metres", "peak_kmh", "peak_acc"]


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


def one_match(match_id: int) -> pd.DataFrame:
    e = load_events(match_id, COLS)
    runs = e[e.event_type == "off_ball_run"].reset_index(drop=True)
    t = pd.read_parquet(PROCESSED / f"tracking/{match_id}.parquet",
                        columns=["player_id", "frame", "segment", "speed", "acc", "implausible", "is_detected"])
    by = {k: g.set_index("frame") for k, g in t[t.player_id.isin(runs.player_id)].groupby("player_id")}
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
    return pd.concat([runs, pd.DataFrame(out)], axis=1)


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
             "sprint_metres", "peak_kmh", "peak_acc"]].round(1).to_string(index=False))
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
    share.round(4).to_csv(REPORTS / "phase3_unserved_hi_share.csv")
    print("share of high-intensity run metres that were not ...")
    print(share.round(3).to_string())

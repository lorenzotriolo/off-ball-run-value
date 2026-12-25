"""Gate 1a: event position vs tracking at frame_start, plus checks that are not circular."""
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

from offball.events import load_events
from offball.paths import CONFIG, PROCESSED, REPORTS, match_ids

A, FPS = CONFIG["gate_a"], CONFIG["tracking"]["fps"]


def one_match(match_id: int) -> dict:
    e = load_events(match_id, ["player_id", "frame_start", "frame_end", "x_start", "y_start", "speed_avg"])
    e = e.dropna(subset=["x_start", "y_start", "player_id"])
    t = pd.read_parquet(PROCESSED / f"tracking/{match_id}.parquet",
                        columns=["frame", "player_id", "x", "y", "speed", "is_detected"])
    idx = t.set_index(["frame", "player_id"])
    ex, ey = (e.x_start * e.to_home).to_numpy(), (e.y_start * e.to_home).to_numpy()

    def distance(lag: int) -> np.ndarray:
        p = idx.reindex(pd.MultiIndex.from_arrays([e.frame_start + lag, e.player_id]))
        return np.hypot(p.x.to_numpy() - ex, p.y.to_numpy() - ey)

    d = distance(0)
    lags = range(-A["lags_frames"], A["lags_frames"] + 1)
    best_lag = min(lags, key=lambda k: np.nanmean(distance(k)))

    # ball next to the player at the start of a possession, ball detected
    f = pd.read_parquet(PROCESSED / f"frames/{match_id}.parquet").set_index("frame")
    pp = e[e.event_type == "player_possession"]
    ball = f.reindex(pp.frame_start)
    who = idx.reindex(pd.MultiIndex.from_arrays([pp.frame_start, pp.player_id]))
    gap = np.hypot(ball.ball_x.to_numpy(float) - who.x.to_numpy(), ball.ball_y.to_numpy(float) - who.y.to_numpy())
    gap = gap[ball.ball_detected.fillna(False).to_numpy(bool)]

    # smoothed speed vs SkillCorner's own speed_avg (detected frames, as in their definition)
    det = t[t.is_detected]
    by_player = {k: (g.frame.to_numpy(), g.speed.to_numpy()) for k, g in det.groupby("player_id")}
    ratio, never_detected = [], 0
    for r in e[(e.event_type == "off_ball_run") & e.speed_avg.notna()].itertuples():
        if r.player_id not in by_player:  # never detected in this match, so no comparable speed
            never_detected += 1
            continue
        fr, sp = by_player[r.player_id]
        i, j = np.searchsorted(fr, [r.frame_start, r.frame_end + 1])
        if j > i:
            ratio.append(np.nanmean(sp[i:j]) * 3.6 / r.speed_avg)
    return dict(match_id=match_id, events=len(e), found=float(np.mean(~np.isnan(d))),
                median_m=float(np.nanmedian(d)), p95_m=float(np.nanpercentile(d, 95)),
                over_1m=float(np.mean(d[~np.isnan(d)] > 1)), best_lag=best_lag,
                ball_gap_median_m=float(np.nanmedian(gap)), run_speed_ratio=float(np.median(ratio)), runs_skipped=never_detected)


if __name__ == "__main__":
    with ProcessPoolExecutor(CONFIG["tracking"]["n_workers"]) as ex:
        t = pd.DataFrame(ex.map(one_match, match_ids()))
    t.round(4).to_csv(REPORTS / "phase1_gate_a.csv", index=False)
    print(t.round(3).to_string(index=False))
    assert (t.median_m < A["max_median_m"]).all(), "GATE 1a FAILED"
    assert (t.best_lag == 0).all(), "events and tracking are out of sync"
    assert (t.run_speed_ratio - 1).abs().max() < 0.01, "smoothing changes run speed by more than 1%"
    print(f"GATE 1a PASSED: worst match median {t.median_m.max():.2f} m, worst p95 {t.p95_m.max():.2f} m")

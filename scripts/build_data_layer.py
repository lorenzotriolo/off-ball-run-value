"""Raw JSONL to Parquet: data/processed/{tracking,frames}/<match>.parquet and players.parquet."""
from concurrent.futures import ProcessPoolExecutor

import pandas as pd

from offball.kinematics import add_implausible, add_kinematics, add_segments
from offball.events import load_events
from offball.paths import CONFIG, PROCESSED, REPORTS, match_ids
from offball.tracking import load_players, read_tracking

T, S = CONFIG["tracking"], CONFIG["smoothing"]


def build(match_id: int) -> dict:
    pos, frames = read_tracking(match_id)
    pos = add_segments(pos, T["fps"], T["max_step_speed_ms"])
    pos = add_kinematics(pos, T["fps"], S["window"], S["polyorder"])
    pos = add_implausible(pos, T["max_plausible_speed_ms"], T["max_plausible_acc_ms2"])
    same = (pos.player_id.diff() == 0) & (pos.period.diff() == 0) & (pos.frame.diff() == 1)
    jumps = int((same & (pos.segment.diff() == 1)).sum())
    max_speed = float(pos.speed.max())
    bad = set(map(tuple, pos.loc[pos.implausible, ["player_id", "frame"]].to_numpy()))
    e = load_events(match_id, ["player_id", "frame_start", "frame_end"])
    runs = e[e.event_type == "off_ball_run"]
    hit = sum(any((r.player_id, f) in bad for f in range(r.frame_start, r.frame_end + 1)) for r in runs.itertuples())
    floats = ["x", "y", "vx", "vy", "speed", "acc"]
    pos = pos.astype({c: "float32" for c in floats} | {"attack_sign": "int8", "period": "int8",
                                                       "frame": "int32", "player_id": "int32"})
    pos.sort_values(["frame", "player_id"]).to_parquet(PROCESSED / f"tracking/{match_id}.parquet", index=False)
    frames.to_parquet(PROCESSED / f"frames/{match_id}.parquet", index=False)
    return dict(match_id=match_id, rows=len(pos), jumps=jumps, no_speed=float(pos.speed.isna().mean()),
                max_speed_ms=max_speed,
                implausible=float(pos.implausible.mean()), runs=len(runs), runs_with_implausible=hit, teams_ok=bool(frames.n_players.isin([0, *range(18, 23)]).all()))


if __name__ == "__main__":
    for sub in ("tracking", "frames"):
        (PROCESSED / sub).mkdir(parents=True, exist_ok=True)
    pd.concat([load_players(m) for m in match_ids()]).to_parquet(PROCESSED / "players.parquet", index=False)
    with ProcessPoolExecutor(T["n_workers"]) as ex:
        t = pd.DataFrame(ex.map(build, match_ids()))
    t.round(5).to_csv(REPORTS / "phase1_build.csv", index=False)
    print(t.round(4).to_string(index=False))
    assert t.teams_ok.all(), "a frame has an impossible number of players"
    print(f"runs with an implausible frame: {t.runs_with_implausible.sum()} of {t.runs.sum()}")

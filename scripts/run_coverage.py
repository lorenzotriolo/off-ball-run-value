"""Feasibility for the ghost defender: how much of the defence is really seen around runs?

For each off-ball run, at run start and +1 s / +2 s, report whether the frame has players,
the share of opposing outfield players that are detected, and the same for the nearest five.
"""
import json
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import orjson
import pandas as pd

from audit_phase0 import DATA, N_WORKERS, ROOT, load_events

LAGS_FRAMES = (0, 10, 20)  # tracking is 10 fps
NEAREST = 5


def one_match(args: tuple[int, pd.DataFrame]) -> list[dict]:
    match_id, runs = args
    folder = DATA / f"matches/{match_id}"
    players = json.loads((folder / f"{match_id}_match.json").read_text(encoding="utf8"))["players"]
    team = {a["id"]: a["team_id"] for a in players}
    keepers = {a["id"] for a in players if a["player_role"]["name"] == "Goalkeeper"}
    wanted = {f + lag for f in runs.frame_start for lag in LAGS_FRAMES}
    frames = {}
    with open(folder / f"{match_id}_tracking_extrapolated.jsonl", "rb") as fh:
        for line in fh:
            fr = orjson.loads(line)
            if fr["frame"] in wanted:
                frames[fr["frame"]] = fr["player_data"]
    rows = []
    for r in runs.itertuples():
        for lag in LAGS_FRAMES:
            data = frames.get(r.frame_start + lag, [])
            me = next((a for a in data if a["player_id"] == r.player_id), None)
            opp = [a for a in data if team[a["player_id"]] != r.team_id and a["player_id"] not in keepers]
            row = dict(match_id=match_id, lag_s=lag / 10, usable=me is not None and bool(opp))
            if row["usable"]:
                det = np.array([a["is_detected"] for a in opp], dtype=float)
                dist = np.array([np.hypot(a["x"] - me["x"], a["y"] - me["y"]) for a in opp])
                near = det[np.argsort(dist)[:NEAREST]]
                row |= dict(detected_all=det.mean(), detected_near=near.mean(), near_all_seen=near.all())
            rows.append(row)
    return rows


if __name__ == "__main__":
    e = load_events()
    runs = e.loc[e.event_type == "off_ball_run", ["match_id", "frame_start", "player_id", "team_id"]]
    with ProcessPoolExecutor(N_WORKERS) as ex:
        d = pd.DataFrame([r for rows in ex.map(one_match, list(runs.groupby("match_id"))) for r in rows])
    cols = ["usable", "detected_all", "detected_near", "near_all_seen"]
    per_match = d.assign(**{c: d[c].astype(float) for c in cols}).groupby(["lag_s", "match_id"])[cols].mean()
    out = per_match.groupby("lag_s").agg(["mean", "min", "max"]).round(3)
    out.to_csv(ROOT / "reports/phase0_run_coverage.csv")
    print(out.T.to_string())

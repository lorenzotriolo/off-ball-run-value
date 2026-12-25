"""Raw SkillCorner JSONL to oriented tables. Home team attacks left to right in both periods."""
import json

import orjson
import pandas as pd

from offball.paths import RAW


def load_match(match_id: int) -> dict:
    return json.loads((RAW / f"matches/{match_id}/{match_id}_match.json").read_text(encoding="utf8"))


def load_players(match_id: int) -> pd.DataFrame:
    """Players who took the pitch, with minutes and role."""
    m = load_match(match_id)
    rows = []
    for a in m["players"]:
        t = a["playing_time"]["total"]
        if t is not None:  # None = unused substitute
            rows.append(dict(match_id=match_id, player_id=a["id"], team_id=a["team_id"],
                             name=a["short_name"], is_home=a["team_id"] == m["home_team"]["id"],
                             role=a["player_role"]["name"], minutes=t["minutes_played"],
                             start_frame=t["start_frame"], end_frame=t["end_frame"]))
    return pd.DataFrame(rows)


def home_sign(match: dict) -> dict[int, int]:
    """Factor per period that makes the home team attack left to right."""
    sides = match["home_team_side"]
    assert len(sides) == 2 and set(sides) == {"left_to_right", "right_to_left"}
    return {i + 1: (1 if s == "left_to_right" else -1) for i, s in enumerate(sides)}


def read_tracking(match_id: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return (player positions, frame table with ball and possession). Frames outside periods are dropped."""
    m = load_match(match_id)
    sign = home_sign(m)
    home = {a["id"]: a["team_id"] == m["home_team"]["id"] for a in m["players"]}
    team = {a["id"]: a["team_id"] for a in m["players"]}
    pos, frames = [], []
    with open(RAW / f"matches/{match_id}/{match_id}_tracking_extrapolated.jsonl", "rb") as fh:
        for line in fh:
            f = orjson.loads(line)
            p = f["period"]
            if p is None:
                continue
            s, n, b = sign[p], f["frame"], f["ball_data"]
            has_ball = b["x"] is not None
            frames.append((n, p, len(f["player_data"]), f["possession"]["group"], f["possession"]["player_id"],
                           s * b["x"] if has_ball else None, s * b["y"] if has_ball else None, b["z"],
                           bool(b["is_detected"])))
            for a in f["player_data"]:
                i = a["player_id"]
                pos.append((n, p, i, team[i], 1 if home[i] else -1, s * a["x"], s * a["y"], a["is_detected"]))
    players = pd.DataFrame(pos, columns=["frame", "period", "player_id", "team_id", "attack_sign",
                                         "x", "y", "is_detected"])
    frame_table = pd.DataFrame(frames, columns=["frame", "period", "n_players", "possession_group",
                                                "possession_player_id", "ball_x", "ball_y", "ball_z",
                                                "ball_detected"])
    return players, frame_table

"""Dynamic events. Native orientation: the team in possession attacks left to right."""
import numpy as np
import pandas as pd

from offball.paths import RAW
from offball.tracking import home_sign, load_match


def load_events(match_id: int, columns: list[str]) -> pd.DataFrame:
    """Load selected columns and add `to_home`: multiply x and y by it to get the tracking frame of reference."""
    need = list(dict.fromkeys(["match_id", "event_id", "event_type", "period", "attacking_side", *columns]))
    e = pd.read_csv(RAW / f"matches/{match_id}/{match_id}_dynamic_events.csv", usecols=need, low_memory=False)
    assert e.attacking_side.isin(["left_to_right", "right_to_left"]).all()
    pitch_sign = np.where(e.attacking_side == "left_to_right", 1, -1)
    return e.assign(to_home=pitch_sign * e.period.map(home_sign(load_match(match_id))).to_numpy())


def paint(n_frames: int, layers: list[tuple]) -> np.ndarray:
    """Label frames from (start, end, label) spans, ends included. Later layers overwrite earlier ones; 0 = no label."""
    out = np.zeros(n_frames, int)
    for start, end, label in layers:
        for a, b, v in zip(start, end, label):
            out[int(a): int(b) + 1] = v
    return out


def possession(match_id: int, n_frames: int, home_team_id: int) -> tuple[np.ndarray, np.ndarray]:
    """Team in possession (+1 home, -1 away, 0 none) and id of the ball carrier (0 = none) per frame.

    Built from phases of play, overwritten by logged runs, overwritten by player possessions. The possession
    label inside the tracking file is NOT used: it disagrees with the events in about 13% of frames.
    """
    side = lambda team: np.where(team == home_team_id, 1, -1)  # noqa: E731
    ph = pd.read_csv(RAW / f"matches/{match_id}/{match_id}_phases_of_play.csv",
                     usecols=["frame_start", "frame_end", "team_in_possession_id"])
    e = load_events(match_id, ["team_id", "player_id", "frame_start", "frame_end"])
    runs, own = e[e.event_type == "off_ball_run"], e[e.event_type == "player_possession"]
    team = paint(n_frames, [(d.frame_start, d.frame_end, side(d[c])) for d, c in
                            ((ph, "team_in_possession_id"), (runs, "team_id"), (own, "team_id"))])
    return team, paint(n_frames, [(own.frame_start, own.frame_end, own.player_id)])

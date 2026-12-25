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

"""Velocity and acceleration from 10 fps positions, computed inside unbroken segments."""
import numpy as np
import pandas as pd
from scipy.signal import savgol_coeffs, savgol_filter

KEY = ["player_id", "period", "frame"]


def add_segments(d: pd.DataFrame, fps: int, max_step_speed_ms: float) -> pd.DataFrame:
    """Label unbroken runs of consecutive frames; a jump faster than the limit starts a new one."""
    d = d.sort_values(KEY, ignore_index=True)
    assert not d.duplicated(KEY).any(), "player appears twice in a frame"
    step_ms = np.hypot(d.x.diff(), d.y.diff()) * fps
    new = ((d.player_id.diff() != 0) | (d.period.diff() != 0) | (d.frame.diff() != 1)
           | (step_ms > max_step_speed_ms))
    return d.assign(segment=new.cumsum().astype("int32"))


def add_kinematics(d: pd.DataFrame, fps: int, window: int, polyorder: int) -> pd.DataFrame:
    """Add vx, vy, speed (m/s) and acc (m/s2, along the direction of motion).

    Position is fitted locally by a polynomial; its derivatives are velocity and acceleration.
    acc = (v . a) / |v| is the rate of change of speed. Segments shorter than the window stay NaN.
    """
    assert window % 2 == 1 and window > polyorder >= 2
    n = len(d)
    out = {k: np.full(n, np.nan) for k in ("vx", "vy", "ax", "ay")}
    seg = d.segment.to_numpy()
    starts = np.flatnonzero(np.r_[True, seg[1:] != seg[:-1]])
    ends = np.r_[starts[1:], n]
    xy = {"x": d.x.to_numpy(float), "y": d.y.to_numpy(float)}
    for s, e in zip(starts, ends):
        if e - s < window:
            continue
        for c in "xy":
            for prefix, order in (("v", 1), ("a", 2)):
                out[prefix + c][s:e] = savgol_filter(xy[c][s:e], window, polyorder, deriv=order, delta=1 / fps)
    speed = np.hypot(out["vx"], out["vy"])
    dot = out["vx"] * out["ax"] + out["vy"] * out["ay"]
    acc = np.divide(dot, speed, out=np.zeros(n), where=speed > 1e-6)
    acc[np.isnan(speed)] = np.nan
    return d.assign(vx=out["vx"], vy=out["vy"], speed=speed, acc=acc)


def add_implausible(d: pd.DataFrame, max_speed_ms: float, max_acc_ms2: float) -> pd.DataFrame:
    """Flag frames beyond human limits (tracking artefacts). Values are kept: users must filter on the flag."""
    return d.assign(implausible=(d.speed > max_speed_ms) | (d.acc.abs() > max_acc_ms2))


def causal_velocity(d: pd.DataFrame, fps: int, window: int, polyorder: int) -> pd.DataFrame:
    """Add cvx, cvy: velocity at the last point of a polynomial fitted to the past `window` frames only.

    Use these, not vx and vy, as inputs of any forecast. `d` must be sorted by player, period, frame.
    """
    c = savgol_coeffs(window, polyorder, deriv=1, delta=1 / fps, pos=window - 1, use="dot")
    seg = d.segment.to_numpy()
    full = np.zeros(len(d), bool)
    full[window - 1:] = seg[window - 1:] == seg[: len(d) - window + 1]
    out = {}
    for axis in "xy":
        p = d[axis].to_numpy(float)
        v = np.full(len(d), np.nan)
        v[window - 1:] = np.convolve(p, c[::-1], mode="valid")
        out["cv" + axis] = np.where(full, v, np.nan)
    return d.assign(**out)

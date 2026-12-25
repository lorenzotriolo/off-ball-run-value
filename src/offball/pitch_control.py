"""Pitch control from time to intercept.

A player keeps his velocity for a reaction time r, then runs straight to s at v_max:
    t_i(s) = r + |s - (p_i + v_i r)| / v_max
Each player's influence decays exponentially with his arrival time, and control is the attack's share:
    C(s) = A / (A + D),  A = sum_attack exp(-beta t_i),  D = sum_defence exp(-beta t_i)
With `ball_time`, arrivals before the ball count as arriving with it: t_i <- max(t_i, T).
"""
import numpy as np
from scipy.special import expit, logsumexp


def arrival_time(s, p, v, reaction_s: float, max_speed_ms: float):
    """s: (..., 1, 2) points; p, v: (..., players, 2) in metres and m/s. Returns seconds (..., players)."""
    return reaction_s + np.linalg.norm(s - (p + v * reaction_s), axis=-1) / max_speed_ms


def control(t, is_attack, beta: float, ball_time=None):
    """t: (..., players) arrival times, NaN for absent players. Returns attacking control in [0, 1]."""
    if ball_time is not None:
        t = np.maximum(t, np.asarray(ball_time)[..., None])
    e = np.where(np.isnan(t), -np.inf, -beta * t)
    a = logsumexp(np.where(is_attack, e, -np.inf), axis=-1)
    d = logsumexp(np.where(is_attack, -np.inf, e), axis=-1)
    return expit(a - d)

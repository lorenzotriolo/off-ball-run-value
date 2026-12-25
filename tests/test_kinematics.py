"""Checks against motions with an exact answer."""
import numpy as np
import pandas as pd
import pytest

from offball.kinematics import add_kinematics, add_segments, causal_velocity

FPS = 10


def track(x, y, frames=None):
    n = len(x)
    return pd.DataFrame(dict(player_id=1, period=1, frame=np.arange(n) if frames is None else frames, x=x, y=y))


def run(d, window=7):
    return add_kinematics(add_segments(d, FPS, 12.0), FPS, window, 2)


def test_constant_acceleration_is_exact():
    t = np.arange(40) / FPS
    d = run(track(0.6 * (2 * t + 0.5 * 1.5 * t**2), 0.8 * (2 * t + 0.5 * 1.5 * t**2)))
    np.testing.assert_allclose(d.speed, 2 + 1.5 * t, atol=1e-9)
    np.testing.assert_allclose(d.acc, 1.5, atol=1e-9)


def test_circular_motion_has_no_tangential_acceleration():
    t = np.arange(100) / FPS
    d = run(track(20 * np.cos(0.25 * t), 20 * np.sin(0.25 * t)))
    inner = d.iloc[3:-3]  # the first and last half-window use a one-sided fit
    np.testing.assert_allclose(inner.speed, 5.0, atol=0.005)
    assert inner.acc.abs().max() < 0.01


def test_mirroring_the_pitch_changes_nothing_physical():
    rng = np.random.default_rng(0)
    x, y = np.cumsum(rng.normal(0, 0.1, (2, 60)), axis=1)
    a, b = run(track(x, y)), run(track(-x, -y))
    np.testing.assert_allclose(a.speed, b.speed)
    np.testing.assert_allclose(a.acc, b.acc)


def test_gap_and_jump_break_segments_and_short_segments_are_nan():
    x = np.r_[np.arange(20) * 0.5, 100 + np.arange(20) * 0.5]  # 90 m jump at index 20
    assert add_segments(track(x, x * 0), FPS, 12.0).segment.nunique() == 2
    frames = np.r_[np.arange(20), np.arange(50, 54)]  # 4 frames after a gap
    d = run(track(np.arange(24) * 0.5, np.zeros(24), frames))
    assert d.speed[:20].notna().all() and d.speed[20:].isna().all()


def test_duplicate_frames_are_rejected():
    with pytest.raises(AssertionError):
        add_segments(track([0, 1], [0, 1], [3, 3]), FPS, 12.0)


def test_causal_velocity_is_exact_and_blind_to_the_future():
    t = np.arange(30) / FPS
    x = 2 * t + 0.5 * 1.5 * t**2
    d = causal_velocity(add_segments(track(x, -x), FPS, 12.0), FPS, 7, 2)
    np.testing.assert_allclose(d.cvx[6:], (2 + 1.5 * t)[6:], atol=1e-9)
    assert d.cvx[:6].isna().all()
    changed = np.where(np.arange(30) > 15, x + 0.3, x)  # future altered after frame 15
    e = causal_velocity(add_segments(track(changed, -x), FPS, 12.0), FPS, 7, 2)
    np.testing.assert_allclose(e.cvx[6:16], d.cvx[6:16])

import numpy as np

from offball.pitch_control import arrival_time, control

P = np.array([[0.0, 0.0], [10.0, 0.0]])
ATT = np.array([True, False])


def c(point, v=np.zeros((2, 2)), beta=2.0):
    return control(arrival_time(np.array([point]), P, v, 0.7, 5.0), ATT, beta)


def test_midpoint_is_even_and_control_sums_to_one():
    assert np.isclose(c([5.0, 3.0]), 0.5)
    t = arrival_time(np.array([[2.0, 1.0]]), P, np.zeros((2, 2)), 0.7, 5.0)
    assert np.isclose(control(t, ATT, 2.0) + control(t, ~ATT, 2.0), 1.0)


def test_closer_and_faster_towards_the_point_means_more_control():
    assert c([2.0, 0.0]) > 0.9 > 0.1 > c([8.0, 0.0])
    assert c([5.0, 0.0], v=np.array([[4.0, 0.0], [0.0, 0.0]])) > 0.5


def test_ball_time_equalises_players_already_there_and_absent_players_are_ignored():
    t = np.array([1.0, 1.5])
    assert np.isclose(control(t, ATT, 4.0, ball_time=2.0), 0.5)
    assert np.isclose(control(np.array([1.0, np.nan, 1.0]), np.array([True, True, False]), 4.0), 0.5)

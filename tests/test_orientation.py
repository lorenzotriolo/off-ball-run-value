import pytest

from offball.tracking import home_sign


def test_home_attacks_right_in_both_periods():
    assert home_sign({"home_team_side": ["right_to_left", "left_to_right"]}) == {1: -1, 2: 1}


def test_missing_or_equal_sides_are_rejected():
    with pytest.raises(AssertionError):
        home_sign({"home_team_side": ["left_to_right", "left_to_right"]})

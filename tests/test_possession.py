import numpy as np

from offball.events import paint


def test_later_layers_win_and_ends_are_included():
    phase, event = ([0, 6], [4, 8], [1, -1]), ([3], [6], [-1])
    np.testing.assert_array_equal(paint(10, [phase, event]), [1, 1, 1, -1, -1, -1, -1, -1, -1, 0])

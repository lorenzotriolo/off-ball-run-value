import numpy as np

from offball.hierarchy import Model


def simulate(rng, n_players=150):
    player = np.repeat(np.arange(n_players), 2)
    N = len(player)
    role, team = rng.integers(0, 5, N), np.repeat(rng.integers(0, 13, n_players), 2)
    n = rng.integers(1, 20, N)
    eff = rng.normal(0, 0.6, n_players)[player] + rng.normal(0, 0.3, N)
    y = np.linspace(-1, 1, 5)[role] + rng.normal(0, 0.3, 13)[team] + eff + rng.normal(0, 0.8 / np.sqrt(n))
    return y, role, team, player, n, eff


def test_recovers_known_effects_and_shrinks_noisy_rows():
    rng = np.random.default_rng(1)
    y, role, team, player, n, eff = simulate(rng)
    m = Model(y, role, team, player, n, np.log(np.full(5, 0.8)), np.full(5, 0.1), True)
    th = m.sample(rng, 1, 600, 400)[0]
    sd = np.median(th[:, :3], axis=0)
    assert abs(sd[1] - 0.6) < 0.15 and abs(sd[2] - 0.3) < 0.15
    draws = [m.effects(t, rng) for t in th[::4]]
    post = np.array([d["player"][player] + d["row"] for d in draws])
    est, lo, hi = post.mean(0), *np.quantile(post, [0.05, 0.95], axis=0)
    assert 0.82 < np.mean((eff > lo) & (eff < hi)) < 0.97  # 90% interval
    naive = y - np.array([y[role == r].mean() for r in range(5)])[role]
    assert np.mean((est - eff) ** 2) < np.mean((naive - eff) ** 2)
    assert post.std(0)[n <= 2].mean() > post.std(0)[n >= 10].mean()


def test_fast_solve_matches_dense_matrix():
    rng = np.random.default_rng(2)
    y, role, team, player, n, _ = simulate(rng, 60)
    for with_player in (True, False):
        m = Model(y, role, team, player, n, np.zeros(5), np.ones(5), with_player)
        th = np.r_[[0.4, 0.7, 0.3][: len(m.names) - 1] + [0.3], rng.normal(-0.3, 0.2, 5)]
        x, logdet = m.solve(th, y)
        V = m.cov(th)
        np.testing.assert_allclose(x, np.linalg.solve(V, y), rtol=1e-6, atol=1e-8)
        np.testing.assert_allclose(logdet, np.linalg.slogdet(V)[1], rtol=1e-9)

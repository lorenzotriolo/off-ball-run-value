"""Gaussian partial-pooling model for one metric, fitted on its marginal likelihood.

y_i = role[i] + team[i] + player[i] + row[i] + e_i,   e_i ~ N(0, sw[role]^2 / n_i)
Effects are integrated out exactly, leaving only the SDs to sample (adaptive Metropolis; signal SDs
on the linear scale, because some are close to zero, noise SDs on the log scale).
y is in units of the between-row SD of its own role, so one signal SD fits all roles. Role means have a N(0, 10^2) prior, SDs are half-normal(1),
and log sw is normal around the value estimated from the 20 matches.

Covariance = diagonal + one rank-1 block per player + low rank (role, team). Sherman-Morrison and
Woodbury identities give solves and determinants in O(N) instead of O(N^3); a test checks them
against the dense matrix.
"""
import numpy as np
from scipy.linalg import cho_solve

ROLE_PRIOR_VAR = 100.0


def one_hot(codes: np.ndarray) -> np.ndarray:
    return np.eye(codes.max() + 1)[codes]


class Model:
    def __init__(self, y, role, team, player, n, log_sw, log_sw_sd, with_player: bool):
        assert len(y) == len(role) == len(team) == len(player) == len(n) and (n > 0).all()
        self.y, self.role, self.n, self.player = y, role, n, player
        self.with_player = with_player
        self.log_sw, self.log_sw_sd = log_sw, log_sw_sd
        self.Z = {"team": one_hot(team)}
        if with_player:
            self.Z["player"] = one_hot(player)
        self.X = one_hot(role)
        self.names = [*self.Z, "row"]
        self.order = np.argsort(player, kind="stable")
        self.first = np.flatnonzero(np.r_[True, np.diff(player[self.order]) != 0])
        self.K = [z @ z.T for z in self.Z.values()]
        self.K0 = ROLE_PRIOR_VAR * self.X @ self.X.T

    def split(self, theta):
        k = len(self.names)
        return theta[:k], np.exp(theta[k:])

    def cov(self, theta):
        sd, sw = self.split(theta)
        V = self.K0.copy()
        for s, K in zip(sd, self.K):
            V += s**2 * K
        V[np.diag_indices_from(V)] += sd[-1] ** 2 + sw[self.role] ** 2 / self.n
        return V

    def solve(self, theta, b):
        """Return (V^-1 b, log det V)."""
        sd, sw = self.split(theta)
        d = sd[-1] ** 2 + sw[self.role] ** 2 / self.n
        U = np.hstack([np.sqrt(ROLE_PRIOR_VAR) * self.X, sd[0] * self.Z["team"]])
        R = np.column_stack([b, U]) / d[:, None]
        logdet = np.log(d).sum()
        if self.with_player:
            v = sd[1] ** 2
            g = 1 + v * np.bincount(self.player, 1 / d)
            block = np.add.reduceat(R[self.order], self.first, axis=0)
            R = R - v * (block / g[:, None])[self.player] / d[:, None]
            logdet += np.log(g).sum()
        M = np.eye(U.shape[1]) + U.T @ R[:, 1:]
        L = np.linalg.cholesky(M)
        x = R[:, 0] - R[:, 1:] @ cho_solve((L, True), U.T @ R[:, 0], check_finite=False)
        return x, logdet + 2 * np.log(np.diag(L)).sum()

    def logpost(self, theta):
        if theta[: len(self.names)].min() <= 0:
            return -np.inf
        x, logdet = self.solve(theta, self.y)
        sd, _ = self.split(theta)
        prior = (-0.5 * sd**2).sum()  # half-normal(1)
        prior += (-0.5 * ((theta[len(sd):] - self.log_sw) / self.log_sw_sd) ** 2).sum()
        return -0.5 * self.y @ x - 0.5 * logdet + prior

    def sample(self, rng, chains, warmup, draws):
        """Adaptive Metropolis; adaptation stops at the end of warm-up. Returns (chains, draws, dim)."""
        k, d = len(self.names), len(self.names) + len(self.log_sw)
        out = np.empty((chains, draws, d))
        for c in range(chains):
            x = np.r_[rng.uniform(0.1, 0.8, k), self.log_sw + 0.5 * self.log_sw_sd * rng.normal(size=d - k)]
            lp, C, scale, hist = self.logpost(x), np.diag(np.r_[np.full(k, 0.01), self.log_sw_sd**2]), 2.38**2 / d, []
            P = np.linalg.cholesky(scale * C)
            for i in range(warmup + draws):
                z = x + P @ rng.normal(size=d)
                lz = self.logpost(z)
                if np.log(rng.uniform()) < lz - lp:
                    x, lp = z, lz
                if i < warmup:
                    hist.append(x)
                    if i >= 200 and i % 50 == 0:
                        C = np.cov(np.array(hist[i // 2:]).T) + 1e-5 * np.eye(d)
                        P = np.linalg.cholesky(scale * C)
                else:
                    out[c, i - warmup] = x
        return out

    def effects(self, theta, rng):
        """One joint draw of all effects given the SDs (simulate from the prior, then correct on the data)."""
        sd, sw = self.split(theta)
        b = rng.normal(0, np.sqrt(ROLE_PRIOR_VAR), self.X.shape[1])
        u = {k: rng.normal(0, s, z.shape[1]) for (k, z), s in zip(self.Z.items(), sd)}
        r = rng.normal(0, sd[-1], len(self.y))
        noise = rng.normal(0, sw[self.role] / np.sqrt(self.n))
        sim = self.X @ b + sum(z @ u[k] for k, z in self.Z.items()) + r + noise
        w = self.solve(theta, self.y - sim)[0]
        eff = {"role": b + ROLE_PRIOR_VAR * self.X.T @ w, "row": r + sd[-1] ** 2 * w}
        for (k, z), s in zip(self.Z.items(), sd):
            eff[k] = u[k] + s**2 * z.T @ w
        return eff


def rhat(x: np.ndarray) -> float:
    """Split R-hat of one parameter, x shaped (chains, draws)."""
    h = x.shape[1] // 2
    s = np.concatenate([x[:, :h], x[:, h:2 * h]])
    w = s.var(axis=1, ddof=1).mean()
    return float(np.sqrt((h - 1) / h + s.mean(axis=1).var(ddof=1) / w))

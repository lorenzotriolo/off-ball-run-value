"""Choose the Savitzky-Golay window on synthetic runs with known speed and acceleration.

Profile: a smooth burst v(t) = vmax/2 * (1 - cos(2 pi t / T)) from rest to vmax and back, with T set
by the peak acceleration (3 or 6 m/s2, plausible for players). Noise is estimated from real detected
tracks; positions are then rounded to 1 cm like the source files.
"""
from itertools import product

import numpy as np
import pandas as pd

from offball.kinematics import add_kinematics, add_segments
from offball.paths import CONFIG, REPORTS, match_ids
from offball.tracking import read_tracking

FPS = CONFIG["tracking"]["fps"]
S = CONFIG["smoothing"]
VMAX_MS = (5.0, 7.0, 9.0)    # running to sprint
AMAX_MS2 = (3.0, 6.0)        # peak acceleration and deceleration
ROUNDING_SD_M = 0.01 / np.sqrt(12)  # positions are stored to 1 cm
N_REP = 200
NOISE_MATCHES = 4


def measured_noise_m() -> float:
    """SD of white position noise: third differences remove smooth motion, var = 20 sd^2."""
    sds = []
    for m in match_ids()[:: 20 // NOISE_MATCHES]:
        p, _ = read_tracking(m)
        p = add_segments(p[p.is_detected].reset_index(drop=True), FPS, CONFIG["tracking"]["max_step_speed_ms"])
        for c in "xy":
            d3 = p.groupby("segment")[c].diff().groupby(p.segment).diff().groupby(p.segment).diff().dropna()
            sds.append(1.4826 * (d3 - d3.median()).abs().median() / np.sqrt(20))  # robust SD
    print("noise sd by match and axis (m):", np.round(sds, 4))
    return float(np.median(sds))


def profile(vmax: float, amax: float) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Analytic position, speed and acceleration sampled at FPS. max |a| = vmax * pi / T = amax."""
    T = np.pi * vmax / amax
    t = np.arange(0, T, 1 / FPS)
    w = 2 * np.pi / T
    return vmax / 2 * (t - np.sin(w * t) / w), vmax / 2 * (1 - np.cos(w * t)), amax * np.sin(w * t)


def main() -> None:
    total_sd = measured_noise_m()  # includes rounding, which the simulation adds back itself
    sd = float(np.sqrt(max(total_sd**2 - ROUNDING_SD_M**2, 0.0)))
    rows = []
    for order, w in product(S["candidate_polyorders"], S["candidate_windows"]):
        if w <= order + 1:  # exact interpolation, no smoothing left
            continue
        rng = np.random.default_rng(S["seed"])  # same noise for every filter
        bias, se_v, se_a = [], [], []
        for vmax, amax in product(VMAX_MS, AMAX_MS2):
            x, v, a = profile(vmax, amax)
            n = len(x)
            d = pd.DataFrame(dict(player_id=np.repeat(np.arange(N_REP), n), period=1,
                                  frame=np.tile(np.arange(n), N_REP),
                                  x=np.round(np.tile(x, N_REP) + rng.normal(0, sd, n * N_REP), 2),
                                  y=np.round(rng.normal(0, sd, n * N_REP), 2)))
            k = add_kinematics(add_segments(d, FPS, CONFIG["tracking"]["max_step_speed_ms"]), FPS, w, order)
            bias.append(k.groupby("player_id").speed.max().mean() / v.max() - 1)
            se_v.append(((k.speed - np.tile(v, N_REP)) ** 2).mean())
            se_a.append(((k.acc - np.tile(a, N_REP)) ** 2).mean())
        rows.append(dict(polyorder=order, window=w, worst_peak_bias=max(bias, key=abs),
                         rmse_speed=np.sqrt(np.mean(se_v)), rmse_acc=np.sqrt(np.mean(se_a))))
    t = pd.DataFrame(rows)
    ok = t[t.worst_peak_bias.abs() < S["max_peak_speed_bias"]]
    t.assign(noise_sd_m=total_sd).round(4).to_csv(REPORTS / "phase1_smoothing.csv", index=False)
    print(t.round(4).to_string(index=False))
    assert len(ok), "no filter meets the peak-speed criterion"
    best = ok.loc[ok.rmse_acc.idxmin()]
    chosen = (int(best.polyorder), int(best.window))
    print("chosen (polyorder, window):", chosen, "| measured noise sd (m):", round(total_sd, 4))
    assert chosen == (S["polyorder"], S["window"]), f"config.toml must hold the chosen filter {chosen}"


if __name__ == "__main__":
    main()

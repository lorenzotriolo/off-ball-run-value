# Plan

Success criteria are fixed here before modelling. Changes are logged at the bottom with a reason.

## Phase 1: data layer
Fixed on 2026-12-25 after inspecting raw noise and orientation, before computing either gate.

- **Frame of reference.** Metres, origin at centre, home team attacks left to right in both periods. `attack_sign` (+1 home, -1 away) turns any row to its own team's attacking direction.
- **Segments.** Kinematics are computed inside unbroken runs of frames per player and period. A step faster than 12 m/s is a tracking jump and breaks the segment. Nothing is interpolated across gaps.
- **Smoothing.** Savitzky-Golay on x and y. Agreement with event `speed_avg` cannot rank filters (raw speed already matches it within 0.5%), so the window is chosen on synthetic runs with known speed and acceleration, using noise measured on detected positions. *Rule:* among windows with peak-speed bias below 1%, take the lowest acceleration RMSE. The gate correlation is not used.
- **Sanity check of the filter on real runs.** Mean run speed vs `speed_avg`: median ratio within 1%.
- **Gate a.** Median event-to-tracking distance at `frame_start` < 1 m. Also per match: p95, share above 1 m, and distance at lags of +/-5 frames (the minimum must be at lag 0). Less circular check: ball-to-player distance at the start of a possession.
- **Gate b.** m/min vs season aggregate, Spearman >= 0.8.
  - Players: outfield, >= 270 min in the 20 matches; only their appearances > 60 min, as in the aggregate.
  - *Primary estimate:* distance / time over observed frames. Expected bias is positive, because missing frames are mostly dead ball.
  - *Sensitivity:* straight-line distance across gaps / minutes played; TIP and OTIP versions.
  - Aggregate rows of a player are combined with weights `count_match` x minutes.
  - Intervals: bootstrap over players and over matches. Bias in m/min and %.

## Phase 2: season profiles
- **H2.** Physical and movement profiles carry player signal beyond role and team.
- **Baselines.** Role mean; role + team mean; no pooling.
- **Model.** Hierarchical partial pooling by role and team. Between-match variance is taken from the 20 matches and assumed to transfer to the season (declared assumption).
- **Success.** For players with several roles, same-player rows are retrieved above chance (permutation within role pairs, 95% interval excludes chance). Archetypes published only if stable under bootstrap (adjusted Rand threshold set before clustering).

## Phase 3: value of movement
- **H3a (pitch control).** Time-to-intercept control predicts pass outcome better than distance alone. *Baseline:* logistic regression on distance. *Success:* lower leave-match-out log loss, interval of the difference excludes 0. Compare with xPass as a benchmark.
- **H3b (ghost defender).** A model trained on no-run windows predicts defender displacement at 1-2 s better than constant velocity. *Success:* lower leave-match-out error (m), interval of the difference excludes 0. Also report a constant-position and a damped-velocity baseline.
- **H3c (unserved value).** Unserved runs are associated with a positive change in danger-weighted control for team-mates, relative to the ghost. *Success:* interval excludes 0 AND placebo runs on random windows give an effect compatible with 0. A null is a publishable result.
- **Primary definition of unserved:** not targeted. Sensitivity: not received.
- **Main threats, to be handled before estimating:**
  1. *Selection of runs.* A run is logged only if the runner was a likely passing option. "No-run windows" can therefore contain unlogged fast movement: define them from tracking speed as well as from the event file.
  2. *Extrapolated defenders.* Extrapolated positions come from a model, so a "reaction" there may be an artefact. Headline estimate needs a detected-defender version (rule 6).
  3. *Ghost gap is not causal.* The gap also contains anything that differs between windows with and without runs (transition, ball zone, score). Match or adjust on these.
  4. *EPV surface.* EPV is SkillCorner's and exists only for ball possessions; the danger surface inherits that support.
  5. *Few clusters.* 20 matches, 7 with Auckland: match bootstrap plus a sensitivity without Auckland.

## Phase 4: portfolio
README, `METHODS.md`, 2-page report, app with 2D run animations, minimal tests, one command to regenerate everything from a clean clone.

## Compute budget
Laptop CPU (10 cores / 12 threads), 24 GB RAM with about 6 GB free at audit time, no CUDA GPU. Consequences: stream tracking per match, at most 4 workers, tabular or small models for the ghost, no large neural networks.

## Extensions (propose after Phase 4, then wait)
Pressing coordination; small GNN receiver model (only if it beats logistic regression); body orientation case study.

## Change log
- Phase 0: outfield sample is 253 players (43 with >= 270 min), not 271 (48).
- Phase 0: event coordinates are already in metres and must not be rescaled before joining to tracking.
- Phase 0: gate 1a is weak evidence. In 10 of 20 matches events and tracking are identical by construction (median distance exactly 0 m). It tests orientation and synchronisation, not positional accuracy. Proposed addition: report p95 and the share above 1 m per match.
- Phase 1, smoothing test: the first synthetic profile (mono-exponential rise and decay) failed every window. It jumped to a deceleration of 6-11 m/s2 or more in one instant, which no player does, and counted rounding noise twice. Replaced by a smooth burst with peak acceleration 3 or 6 m/s2. The selection rule (peak-speed bias < 1%, then lowest acceleration RMSE) is unchanged.
- Phase 1, smoothing candidates: no quadratic filter met the 1% rule (best: 1.7% loss at 5 frames, a property of local quadratics at a speed peak). Cubic filters were added to the candidates instead of loosening the threshold.
- Phase 1, gate b: HSR and sprint (diagnostics, not the gate) were first divided by observed minutes, which inflated the bias to +30% and +45%. The aggregate divides by minutes played; now ours does too.
- Phase 1: frames above 10 m/s or 8 m/s2 are flagged `implausible`, not removed. Added after seeing smoothed speeds of 12-14 m/s; limits come from the league's best season PSV-99 (9.1 m/s). The gates do not use the flag.

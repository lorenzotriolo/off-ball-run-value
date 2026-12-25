# Plan

Success criteria are fixed here before modelling. Changes are logged at the bottom with a reason.

## Phase 1: data layer
- **Method.** Tracking to Parquet once, streamed match by match; metres; attack left to right; smoothed speed and acceleration; event-frame join.
- **Smoothing choice.** Compare candidate filters on held-out quantities (implausible speeds > 12 m/s, agreement with event `speed_avg`), not on the gate correlation itself.
- **Gate a.** Median event-to-tracking distance at `frame_start` < 1 m.
- **Gate b.** Reconstructed m/min vs season aggregate, players >= 270 min: Spearman >= 0.8, with bias.
- **Caution.** Only 43 outfield players qualify, so Spearman carries a wide interval; report it. The aggregate covers the whole season and matches > 60 min, so apply the same 60-minute filter and weight aggregate rows by minutes.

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

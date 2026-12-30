# State

**Current phase:** 4 complete, gate passed; 5a (cause of the failed placebo) complete, cause not found (2026-12-26). H3c not supported: result inconclusive around zero. Extensions not started: waiting for a choice.

## Phase 0 gate
`scripts/audit_phase0.py`: 26 facts confirmed, 2 differ (explained, corrected value asserted), 0 failed.

| Brief says | Data say |
|---|---|
| 271 outfield players, 48 with >= 270 min | Those counts include 18 goalkeepers. Outfield: 253 and 43 |
| Event x/y must be rescaled to the pitch | Already metres. On 104/106 m pitches median distance to tracking is 0.00 m raw, 0.21 m rescaled |

Clarifications: 65% "unserved" means not targeted (not received: 72.5%). The single-match figures (26% empty frames, 59% detected) are typical, but ranges are wide: 20-46% and 49-66%.

## Findings that shape later phases
- Logged runs are pre-selected as likely passing options (spec, score > 0.6), so "no-run windows" may hold unlogged runs. Define them with tracking speed too.
- Event and tracking positions are identical in 10 matches; in the other 10 the median gap is 0.14-0.27 m, and up to 8% of events are more than 1 m away. Probably two processing versions (inference, not documented).
- Defenders around runs: the five nearest are all detected in 56-62% of cases, 38% in the worst match. A detected-only sensitivity is feasible but loses about 40% of runs if strict.
- Highest empty-frame share: 2011166 (46%) and 2017461 (43%); part of it falls outside official periods.

## Decisions
- Data pinned to opendata commit `4340d274`; `data/` is git-ignored; download via `scripts/download_data.py` (LFS checksums verified).
- Speed and acceleration thresholds: SkillCorner Physical glossary, male values (in `config.toml`).
- Open: the glossary describes physical v3 and v4, which count accelerations differently. The version behind the CSV is not stated, so acceleration counts must not be compared with ours until checked.

## Machine
i5-1235U (10 cores / 12 threads), 23.7 GB RAM (6 GB free at audit), Intel Iris Xe, no CUDA, 698 GB disk free. Python 3.13, uv.

## Phase 1 gates
**Gate a, passed.** Median event-to-tracking distance 0-0.27 m per match (limit 1 m). Worst match: p95 1.70 m, 8.1% of events above 1 m. Best lag is 0 frames in all 20 matches. In 10 matches the distance is exactly 0, so there the gate only proves orientation and sync. Less circular: at the start of a possession the detected ball is 1.1-1.3 m from the player (median).

**Gate b, passed.** 43 outfield players, 3 matches each (median), m/min vs season aggregate:

| Ours | Spearman | 95% CI (players) | 95% CI (matches) | Bias |
|---|---|---|---|---|
| All, observed frames (primary) | 0.96 | 0.89-0.98 | 0.91-0.97 | +12.6 m/min (+11%) |
| All, gaps bridged by straight lines | 0.96 | 0.92-0.98 | 0.89-0.97 | -10.3 (-9%) |
| Team in possession | 0.94 | 0.86-0.97 | 0.86-0.95 | +0.8 (+0.6%) |
| Opponent in possession | 0.96 | 0.91-0.98 | 0.91-0.96 | -1.3 (-0.8%) |
| HSR | 0.92 | 0.82-0.96 | 0.83-0.93 | -4% |
| Sprint | 0.87 | 0.73-0.94 | 0.70-0.87 | +7.5% |

The +11% comes from missing frames, mostly dead ball: it vanishes inside possession phases.
Caveat: the season aggregate contains these same matches, so the comparison is not fully independent. It validates the pipeline, not SkillCorner's tracking.

**Smoothing.** Cubic Savitzky-Golay, 7 frames (0.7 s): peak-speed bias 0.2%, best acceleration RMSE (0.21 m/s2) on synthetic bursts. Measured noise is 3.3 mm, almost all 1 cm rounding: the source is already smoothed by SkillCorner, so short accelerations may be damped upstream and we cannot recover them.

**Artefacts.** 12-14 m/s peaks sit at segment edges and detected/extrapolated switches. Flagged frames touch 56 of 9,898 runs (0.6%).

## Phase 2
**Gate, passed.** 90 players with rows in several roles, 310 queries, profiles fitted without player identity. Score = percentile of the player's true row among all rows of the other role.

| Profile | Score | 95% CI | Chance (permutation) | Chance, similar n of matches |
|---|---|---|---|---|
| **Primary: shrunk, role and team removed** | **0.632** | 0.591-0.671 | 0.452 | 0.482 |
| Team-mates only | 0.641 | 0.593-0.689 | 0.521 | 0.592 |
| Rows with >= 3 matches (29 players) | 0.641 | 0.535-0.742 | 0.477 | 0.536 |
| Raw z-scores, role and team removed | 0.595 | 0.556-0.635 | 0.429 | 0.457 |
| Team kept in | 0.718 | 0.680-0.756 | 0.456 | 0.500 |
| Physical only | 0.662 | 0.622-0.702 | 0.488 | 0.524 |
| Movement only | 0.554 | 0.514-0.600 | 0.449 | 0.467 |
| Passing only | 0.570 | 0.528-0.614 | 0.463 | 0.476 |

All permutation p <= 0.0005 (2,000 permutations). True row in the top 10: 29% vs 13% by chance.
Reading: the signal is real but modest. What travels across roles is mostly physical; movement is largely set by the role. Part of the apparent similarity is the team (0.72 vs 0.63). The subset rows are exploratory.

**Validity.** All 15 metrics rebuilt from the 20 matches agree with the season aggregate (Spearman 0.82-0.97).

**Between-match noise.** Player CV 19.9% for HSR and 39.2% for sprint (46 player-rows), against 16.2% and 30.8% in Gregson et al. 2010. Same order, slightly larger; definitions and tracking systems differ.

**Reliability at the median 4-5 matches (share of variance that is signal).** Highest: m/min TIP 0.81, m/min OTIP 0.81, passes attempted 0.79. Lowest: cross-receiver runs 0.32, wide runs 0.54, pass distance 0.56, HSR OTIP 0.57. Cross-receiver and wide runs also have a poor split-half (0.28, 0.08; only 16 player-rows).

**Similarity.** 173 rows with >= 5 matches; `reports/phase2_similarity.csv` gives P(B in top 10 of A). With 26-41 players per role, chance is already 0.25-0.40: read probabilities against it. Wrong for "most similar player" claims; right for ruling players out.

**Archetypes: none published.** 2 of 20 (role, k) solutions passed the first rule narrowly; both fail after correcting for 20 attempts (p = 0.019 and 0.041 vs 0.0025). Profiles inside a role look like a continuum at this sample size.

**Assumptions.** Between-match variance from 20 matches holds for the season; metrics fitted separately (correlated noise ignored); one signal SD per metric in role-SD units.

## Phase 3A
**Literature.** Closest work: Esposito et al. 2026 (Chasing Shadows), which values selected decoy runs with a line-velocity counterfactual and names trajectory prediction as future work. Full positioning in PLAN.md, Phase 3a.

**Physical cost** (9,888 of 9,898 runs; `reports/phase3_run_cost.csv`). Metres >= 20 km/h per run: overlap 17.0 (95% CI 15.6-18.6), behind 11.9, underlap 11.4, cross receiver 11.0, ahead of the ball 6.9, support 6.4, pulling wide 4.3, half-space 2.1, dropping off 2.0, coming short 1.6. Detected-only values are close (support -13%, others within 10%). Share of high-intensity run metres on runs not targeted: 59.4% (56.9-61.8); not received: 69.1% (66.6-71.6). Onset is capped at 2 s before the logged start (45% of runs reach the cap), so duration and total metres are partly conventional.

**Pitch control, H3a confirmed.** Leave-match-out log loss on 15,928 passes: distance 0.417, control 0.313, difference -0.104 (-0.113 to -0.095), better in 20/20 matches; same on well-detected frames (-0.095). SkillCorner xPass is better still (0.256 vs 0.289 on the 15,060 passes where it exists). Parameters: reaction 0.3 s, max speed 5 m/s, beta 6, ball 18 m/s. The target of a failed pass is SkillCorner's inference, which could favour control.

**Ghost defender, gate passed.** Mean error on unseen matches, no-run windows, detected defenders:

| Horizon | Constant velocity | Best simple baseline | Ridge | Ghost | Ghost vs CV (95% CI) |
|---|---|---|---|---|---|
| 1 s | 0.72 m | 0.70 | 0.63 | **0.58** | -0.14 (-0.142 to -0.131) |
| 2 s | 2.35 m | 2.15 | 1.93 | **1.78** | -0.57 (-0.59 to -0.55) |
| 3 s (exploratory) | 4.41 m | 3.72 | 3.32 | **3.09** | -1.32 (-1.37 to -1.26) |

Better in 20/20 matches at every horizon; same conclusion with extrapolated rows. The line-velocity baseline is an adaptation of Esposito et al., not their exact method.

**Transfer to windows with runs: a warning.** Real minus predicted displacement towards own goal, at 2 s: no run 0.00 m; logged run and defender > 25 m away 0.29 (0.23-0.36); 10-25 m 0.51; < 10 m 1.08 (1.00-1.15). Over a quarter of the gap near the runner is a general shift.

**Corrected on 2026-12-26.** The possession label inside the tracking file contradicts the runner's team in about 15% of logged runs, so attackers and defenders were swapped there. Possession now comes from phases, runs and possession events (`offball.events.possession`), with an assertion. All ghost and placebo results here are recomputed. Phase 1 TIP/OTIP rates still use the tracking label: the choice moves mean rates by about 1% (Spearman between the two 0.97).

## Phase 3B: value of unserved runs
**Second ghost** (trained on defenders > 15 m from any runner, with flags for a run elsewhere): mean error 1.78 m at 2 s on unseen matches; mean bias in windows with a logged run 0.008 m.

**Placebo effects** (percentage points of danger-weighted space; version B, `reports/phase3b_placebo.csv`). Expected: 0.

| Placebo | Confirmation half (10 matches) | All 20 matches |
|---|---|---|
| P1 random window (gate in the brief) | 0.000 (-0.016 to 0.021) | 0.008 (-0.006 to 0.023) |
| P2 same window, other player | 0.007 (-0.037 to 0.052) | -0.005 (-0.028 to 0.021) |
| P3 same player 4 s before | **-0.046 (-0.076 to -0.017)** | **-0.035 (-0.063 to -0.009)** |

P3 fails the rule fixed in PLAN.md. It also fails after correcting for three placebos (-0.082 to -0.012), without any single match, and with all near defenders detected. This is a real, small bias before runs start. Its cause is not known. A second plan was fixed in PLAN.md (commit 5146dd4) before any real run was read.

**Main result: H3c is not supported.** Everything here was decided after a failed placebo. Unit: percentage points of danger-weighted space controlled by team-mates 2 s after the run starts; the average scene is about 40 points. `reports/phase3b_value.csv`.

| Not-targeted runs | n | Effect (95% CI) |
|---|---|---|
| **Primary: run minus same player 4 s earlier** | 953 | **0.007 (-0.040 to 0.061)** |
| Secondary: all usable runs minus mean P3 | 5,029 | 0.005 (-0.025 to 0.039) |
| Primary, unweighted area | 953 | 2.6 m2 (-1.2 to 7.0) |

The interval contains 0 in every sensitivity on not-targeted runs (t0 one second earlier, extrapolated defenders, without Auckland, ball kept) and for not-received runs. If the bias is equal before and during the run, an average effect above about 0.06 points is unlikely (see Phase 5a); the data do not prove that it is exactly 0. Usable: 5,029 of 6,447 not-targeted runs (the rest have no detected defender within 10 m or an unusable window).

**By type** (`reports/phase3b_map.csv`, 99.5% intervals; checks in `reports/phase3b_type_check.csv`, added after seeing the map):
- *Dropping off* is the only clear one, and it is negative: -0.22 (-0.33 to -0.13), -29 m2. It survives the placebo matched on position (-0.28) and detected-only (-0.27), but not the paired comparison (-0.06, 95% -0.23 to 0.10). Read as suggestive.
- *Cross receiver* +0.14 (0.01 to 0.27) disappears against the position-matched placebo (0.05, -0.05 to 0.17). No claim.
- Overlap, underlap, cross receiver look both costly and positive on the map; the pattern is not established.
- Targeted runs: paired +0.08 (0.03 to 0.13), secondary 0.02 (-0.02 to 0.06). The two disagree, so no claim.

**Limits.** Only defenders within 10 m and only 2 s after the logged start; reactions before the start are inside the ghost's inputs; swapped defenders have no velocity; offside ignored; runs are pre-selected as passing options.

## Phase 4: portfolio (2026-12-26)

**Gate passed.** The gate comes from the brief: from a clean clone, one command regenerates figures and tables. A fresh clone with a new download ran `scripts/run_all.py` to the end. All 25 tables (4,750 numbers), 5 JSON files, 4 figures and `app/index.html` are identical to the committed ones (`scripts/compare_reports.py`, byte comparison for the rest, line endings ignored). Report wording and figure 4 labels were edited after the full run; those two steps were rerun in the clone and match. 14 tests pass in both copies. The PDF differs only in its bytes, not in the HTML it is printed from.

Time: 48 minutes plus the app step, 10 of them for the download. The log says 160 because the laptop slept during the app step.

Delivered: `README.md`, `METHODS.md`, `report/report.pdf` (2 pages), `app/index.html` (20 animated runs). The app is a static page, not Streamlit: it opens without a server.

**Report rewritten as a LaTeX paper (2026-12-26, after the gate).** Two columns, two pages, same results. It replaces the HTML report. New step `paper_figures`; numbers still come from `reports/`. Tables and app were not touched. Rebuilding twice gives identical files. The citations of Le et al. and Spearman et al. credit ideas; Spearman was not read line by line (see PLAN.md).

**Weak points**
- Same machine and same operating system. Not tried on Linux or macOS.
- The PDF needs the Tectonic LaTeX engine (0.17.0 used); without it the step warns and only writes `report.tex`.
- Clips show single runs, whose values are mostly noise. "Largest" clips are chosen for being extreme; the "typical" ones are there for balance.

## Phase 5a: cause of the P3 bias (2026-12-26)

**No explanation passes the rule fixed in PLAN.md. The cause is still unknown.** Placebo windows only; the main result was not recomputed. `reports/phase5_placebo_cause.csv`.

| Windows | Effect (95% CI) |
|---|---|
| P3, recomputed with new noise draws | -0.036 (-0.061 to -0.013) |
| Matched on position, first draw | -0.024 (-0.041 to -0.009) |
| Matched on position, new draw | -0.013 (-0.026 to 0.000) |
| Matched on position, team keeps the ball 4 s, new draw | -0.015 (-0.029 to -0.002) |
| Other idle team-mate at the same moment | 0.011 (-0.014 to 0.034) |
| Same player, 6 s before | -0.010 (-0.028 to 0.010) |

- *State* passed on the first draw and failed on the redraw. Reading only the first draw would have given a false cause.
- *Matched controls carry a small negative bias of their own,* about 40% of P3 on the new draws. Part of it is selection on the future: windows where the team later loses the ball read +0.032 (0.003 to 0.065), the others -0.020 (-0.035 to -0.006).
- *The rest points to the player about to run,* not to the moment: suggestive (-0.040, -0.075 to -0.002; on the new controls -0.036, -0.074 to 0.002). It is smaller 6 s before, which would fit early reactions, but those windows are partly different ones.
- *Noise* is excluded: the implied bias is +0.004, the wrong sign.

**What it means for the main result.** The bias is not constant: it changes with the lead time, the player and what happens next. So the assumption behind the paired comparison (same bias 4 s before and during the run) is weaker than we thought. The conclusion holds for any bias between 0 and that of P3: not-targeted runs read -0.030 with no correction and +0.005 after removing all of it. A larger negative bias during runs could still hide a gain, and this cannot be excluded.

## Phase 5b: positive control (2026-12-26)

**Not passed: the measure has the wrong sign for a defender pulled out of position.** Known displacements were injected in the real scene of every usable not-targeted run. `reports/phase5_positive_control*.csv`, `reports/phase5_danger_profile.csv`.

| Displacement, paired design (needed: 0.072) | Response (95% CI) |
|---|---|
| Nearest defender follows the runner, 2 m | 0.046 (0.029 to 0.062); 80% power at 3.2 m |
| All near defenders follow, 1 m | 0.115 (0.102 to 0.127); 80% power at 0.6 m |
| Nearest defender pulled 2 m away from goal | -0.074 (-0.090 to -0.058) |
| Nearest defender removed | 0.933 (0.874 to 1.002) |

- *Cause:* the danger surface is flat. 29% of the weight is in the attacking team's own half, 33% in the last 16 m. Not a bug: in a synthetic scene that counts only the last 22 m the same move is a gain.
- *By the rule fixed in PLAN.md the null is uninformative* about space opened by displaced defenders.
- *What the measure does react to:* all near defenders shifting towards the runner. If the P3 bias cancels, an average shift above about 0.5 m is unlikely.
- *What it does not exclude:* one marker dragged by 2-3 m, or a gap opened behind a defender who steps out. The second is counted as a loss.
- *Values by type* use the same weights and inherit the problem.

**Clean clone checked again (2026-12-26).** All steps from `audit_phase0` to Phase 5a ran in one go from the raw data (55 min, data already downloaded). The clone was then updated and the Phase 5b, figure, app and paper steps were run there. All 30 tables (5,108 numbers), 5 JSON files, figures, animation, app and paper are identical.

## Phase 5c: weights that count only what a pass would add (2026-12-26)

**Gate failed, so real runs were not valued.** A second measure, tried after the first gave a null. `reports/phase5c_gate.csv`.

| | G1: danger above the ball's | G2: penalty area only |
|---|---|---|
| Nearest defender 2 m away from goal | 0.0164 (0.0129 to 0.0203), needed 0.0186 | 0.0137 (0.0095 to 0.0185), needed 0.0226 |
| P1 | -0.0054 (-0.0086 to -0.0022) | -0.0012 (-0.0071 to 0.0038) |
| P2 | -0.0118 (-0.0190 to -0.0040) | -0.0119 (-0.0188 to -0.0055) |
| P3 | -0.0070 (-0.0130 to -0.0014) | -0.0007 (-0.0088 to 0.0061) |

- The sign is now right in both: flat weights were the cause found in Phase 5b.
- Precision: by the usual square-root rule G1 would need about 26 matches and G2 about 55 for a 2 m displacement. More matches do not remove the placebo bias.
- The scripts print standard errors only. The effects of real runs under G1 and G2 were never read.

## Phase 6: when, where and for what players sprint (2026-12-26)

Starting point: Allen et al. 2025, 2026 and 2026b (runs in behind). `reports/phase6_*.csv`; 4,592 sprints, 69 km.
- *Whose ball:* 50% of sprint metres come with the opponents in possession (49 to 52). Own team on the ball: centre forwards 65%, centre backs 14%.
- *When:* transitions are 4% of possession time and 27% of sprint metres (21 to 33).
- *What for:* 54% of own-possession sprint metres are in logged runs, 21% with the ball. Of the logged ones 49% are not targeted (45 to 54).
- *Runs in behind:* 18.7 per team and match, 11.9 m above 20 km/h, 45% targeted, 24% received.
- *H6, passed:* the nearest opponent goes above 20 km/h in 73% of sprints, control 8% (main control changed in Phase 8: 28%).
- *Context only:* winners sprint 159 m more than losers per 90 observed minutes (17 to 286, 18 matches).
- *App:* three pages (sprints, players, single runs). Profiles: 210 rows with at least 5 matches, 10 metrics, percentile with a 95% range. `skillcornerviz` was checked and not used: static figures in SkillCorner's own style.

## Phase 7: teams, research and method in the app (2026-12-26)

- *Teams:* `offball.teams`, `scripts/phase7_teams.py`, `reports/phase7_*.csv`. 13 teams, 23 metrics, intervals from the match-to-match variation of a team. Sprint metres per player per 90: from Western United 172 to Brisbane 130.
- *Points (H7, exploratory):* sprint r = 0.64 (0.14 to 0.88), runs in behind 0.26 (-0.34 to 0.71), possession 0.55 (-0.00 to 0.84). Consistent with the Premier League studies, too few teams to say more.
- *App:* new landing page, Teams, Research and Method. The code is now in `app/src/` (one file per page) and `scripts/build_app.py` bundles it into `app/index.html`. Data come from `offball.app_data`. Design notes in `app/DESIGN.md`. The only external call is the web font, with a system fallback.
- *Weak points:* the season files miss substitutes and probably include finals; the interval assumes equal variation across teams; the team interval is not carried into the correlation.

## Phase 8: corrections after a critical review (2026-12-30)

Definitions in PLAN.md, Phase 8, written after exploratory numbers had been seen. The estimator and the main result are unchanged.
- *Cost:* the logged end cuts runs short. Until the player slows below 20 km/h: overlap 18.6 m (logged 17.0), behind 15.9 (11.9), ahead of the ball 8.8 (6.9); total +19%, 75% of it with the team on the ball. Unserved share 54% (52 to 57) against 59%.
- *Defenders move:* paired, 0.72 m (0.56 to 0.89) more towards their own goal than forecast, 20/20 matches, and 0.26 m (0.12 to 0.40) towards the runner. `reports/phase8_defender_shift.csv`. The null on space does not mean that the defence stood still.
- *Sprint control:* a random team-mate instead of a slow one: 73% against 28% (+45 points, 43 to 47), no longer 8%.
- *Weak point still open:* the ghost was never checked close to a runner.
- *A lead, not a cause:* P3 reads -0.049 when the onset of the run hits the 2 s limit and -0.016 otherwise; the difference contains zero (-0.082 to 0.013). Exploratory, not in `reports/`.

## Next: extensions (to be chosen)
1. From the brief: coordinated pressing; receiver model with a small GNN, only if it beats logistic regression; body orientation on 2 matches.

# State

**Current phase:** 1 complete, both gates passed (2026-12-25). Waiting for go-ahead on Phase 2.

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
- Data pinned to opendata commit `4340d274`; `data/` is git-ignored; download via `scripts/download_data.sh` (LFS checksums verified).
- Speed and acceleration thresholds: SkillCorner Physical glossary, male values.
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

## Next: Phase 2
Merge the three season CSVs, hierarchical model with partial pooling, player similarity with uncertainty, archetypes only if stable. Gate: same-player rows across roles retrieved above chance.

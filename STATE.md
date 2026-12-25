# State

**Current phase:** 0 complete, gate passed (audit run on 2026-12-25). Waiting for go-ahead on Phase 1.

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

## Next: Phase 1
Parquet conversion, orientation, smoothing, event sync, gates a and b.

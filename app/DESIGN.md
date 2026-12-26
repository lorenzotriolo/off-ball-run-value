# Design

Reader: a club data department, often on a laptop, sometimes on a phone. The page must feel like football, and stay calm where numbers are read.

**Idea.** The A-Leagues use deep coral and midnight blue. Coral is the pitch: it fills the landing and nothing else. Everywhere else it is a data colour on a plain ground.

| Token | Light | Dark | Role |
|---|---|---|---|
| `--bg` | #ffffff | #0f1433 | page |
| `--panel` | #f3f4fa | #181f47 | controls, tables, pitches |
| `--ink` | #12173a | #eef0fb | text, main button |
| `--muted` | #565c7c | #a5abcc | secondary text |
| `--line` | #d3d7e8 | #343c6b | hairlines |
| `--a` | #d43f2b | #f26a55 | own team, first choice |
| `--b` | #3c4bc4 | #7482f5 | opponents, second choice |
| `--g` | #b87900 | #c98f1c | forecast ("ghost") |
| `--rest` | #a7adc6 | #5f688f | everybody else |
| `--hero` | #ff6b57 | #ff6b57 | landing only, with ink text |

The three data colours pass the lightness, chroma, colour-blindness and contrast checks on both grounds. Colour never works alone: every series has a label. A colour keeps its meaning on every page. No club colours: they would clash with it.

**Type.** The voice of a sports page. Titles in League Gothic, narrow and large, sentence case, one weight. Everything else in Libre Franklin, weights 400 and 600, numbers tabular. Both revive American gothics by Morris Fuller Benton. Without a connection the page falls back to system fonts. Text is never below 12 px; lines stay under 70 characters.

**Layout.** 1200 px. On wide screens a section puts its claim on the left and its evidence on the right; on a phone they stack. Headings state the finding. Hairlines separate rows of data, white space separates sections. Radius 6 px on controls, none on charts. No shadows, no cards.

**Motion.** The replay on the landing and on Runs, both with a pause button and still when the system asks for less motion.

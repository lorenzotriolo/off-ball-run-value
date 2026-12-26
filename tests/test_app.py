"""The app is built from app/src, and its pitch control gives the same values as the Python code."""
import json
import re
import shutil
import subprocess

import numpy as np
import pytest

from offball.paths import ROOT
from offball.pitch_control import arrival_time, control

HTML = (ROOT / "app/index.html").read_text(encoding="utf8")


def constant(name):
    start = re.search(rf"\b{name}\s*=\s*", HTML).end()
    return json.JSONDecoder().raw_decode(HTML, start)[0]


def test_every_source_file_is_in_the_page():
    for f in (ROOT / "app/src/js").glob("*.js"):
        assert f.read_text(encoding="utf8").strip() in HTML, f"{f.name}: run scripts/build_app.py"
    assert (ROOT / "app/src/style.css").read_text(encoding="utf8").strip() in HTML


def test_internal_links_and_ids_exist():
    ids = re.findall(r'\bid="([^"$]+)"', HTML)
    assert len(ids) == len(set(ids))
    pages = {i[5:] for i in ids if i.startswith("page-")}
    for page, _, part in re.findall(r'href="#(\w+)(/(\w+))?"', HTML):
        assert page in pages or page == "main", page
        assert not part or f"m-{part}" in ids, part


@pytest.mark.skipif(not shutil.which("node"), reason="needs Node.js")
def test_browser_pitch_control_matches_python():
    grid, lab, clips = constant("GRID"), constant("LAB"), constant("CLIPS")
    scenes = []
    for c in clips:
        k = c["start"] + 20
        side = [[p for p, a in zip(c["pos"][k], c["attack"]) if p and bool(a) == s] for s in (True, False)]
        scenes.append([*side, c["ball"][k]])
    code = ("const m=require('./app/src/js/control.js');const {grid,lab,scenes}=JSON.parse(require('fs').readFileSync(0));"
            "console.log(JSON.stringify(scenes.map(([a,d,b])=>m.spaceValue(m.controlMap(a,d,b,grid,lab),lab.w))))")
    out = subprocess.run(["node", "-e", code], input=json.dumps(dict(grid=grid, lab=lab, scenes=scenes)), capture_output=True, text=True, check=True, cwd=ROOT)
    x = -52.5 + grid["cell"] * (np.arange(grid["nx"]) + .5)
    y = -34 + grid["cell"] * (np.arange(grid["ny"]) + .5)
    s = np.stack(np.meshgrid(x, y, indexing="ij"), -1).reshape(-1, 2)
    w = np.array(lab["w"])
    for (a, d, ball), js in zip(scenes, json.loads(out.stdout), strict=True):
        p = np.array(a + d, dtype=float)
        t = arrival_time(s[:, None], p, np.zeros_like(p), lab["r"], lab["u"])
        c = control(t, np.arange(len(p)) < len(a), lab["beta"], np.linalg.norm(s - ball, axis=1) / lab["ball"])
        assert abs(100 * (c @ w) / w.sum() - js) < 0.01

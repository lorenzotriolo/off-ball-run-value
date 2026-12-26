/* A pitch on a canvas: used by the landing, the Runs page and the lab on the Method page. */
class Pitch {
  /* view: metres shown [x0, x1]; the width is always the full 68 m plus a margin */
  constructor(canvas, view, look) { this.cv = canvas; this.g = canvas.getContext('2d'); [this.x0, this.x1] = view; this.look = look; }
  colors() { return Object.fromEntries(Object.entries(this.look).map(([k, v]) => [k, v.startsWith('--') ? css(v) : v])); }
  size() {
    const w = this.cv.clientWidth, d = devicePixelRatio || 1;
    if (!w) return false;
    this.S = w / (this.x1 - this.x0); this.W = w; this.H = 72 * this.S;
    this.cv.style.height = this.H + 'px'; this.cv.width = w * d; this.cv.height = this.H * d; this.g.setTransform(d, 0, 0, d, 0, 0);
    this.c = this.colors(); this.R = Math.max(5, 1.15 * this.S);
    return true;
  }
  X(x) { return (x - this.x0) * this.S; }
  Y(y) { return (36 - y) * this.S; }
  at(px, py) { return [px / this.S + this.x0, 36 - py / this.S]; }
  clear() { this.g.globalAlpha = 1; this.g.fillStyle = this.c.ground; this.g.fillRect(0, 0, this.W, this.H); }
  lines() {
    const g = this.g, box = (a, b, c, d) => g.strokeRect(this.X(a), this.Y(d), (c - a) * this.S, (d - b) * this.S);
    g.strokeStyle = this.c.lines; g.lineWidth = 1.5;
    box(-52.5, -34, 52.5, 34); box(-52.5, -20.15, -36, 20.15); box(36, -20.15, 52.5, 20.15); box(-52.5, -9.16, -47, 9.16); box(47, -9.16, 52.5, 9.16);
    g.beginPath(); g.moveTo(this.X(0), this.Y(-34)); g.lineTo(this.X(0), this.Y(34)); g.stroke(); g.beginPath(); g.arc(this.X(0), this.Y(0), 9.15 * this.S, 0, 7); g.stroke();
  }
  cellsOf(values, color, alpha) {
    const h = GRID.cell, g = this.g;
    const x = i => Math.round(this.X(i >= nx ? 52.5 : -52.5 + i * h)), y = j => Math.round(this.Y(-34 + j * h)), nx = values.length / GRID.ny;
    values.forEach((v, i) => { const a = alpha(v), c = Math.floor(i / GRID.ny), r = i % GRID.ny; if (a <= 0) return; g.globalAlpha = a; g.fillStyle = color(v); g.fillRect(x(c), y(r + 1), x(c + 1) - x(c), y(r) - y(r + 1)); });
    g.globalAlpha = 1;
  }
  player(p, color, seen = true, runner = false) {
    const g = this.g, x = this.X(p[0]), y = this.Y(p[1]);
    g.beginPath(); g.arc(x, y, this.R, 0, 7); g.fillStyle = seen ? color : this.c.ground; g.fill(); g.lineWidth = 2; g.strokeStyle = seen ? this.c.ground : color; g.stroke();
    if (runner) { g.beginPath(); g.arc(x, y, this.R + 4, 0, 7); g.strokeStyle = this.c.ink; g.lineWidth = 2.5; g.stroke(); }
  }
  ball(p) { const g = this.g; g.beginPath(); g.arc(this.X(p[0]), this.Y(p[1]), this.R * .55, 0, 7); g.fillStyle = this.c.ball; g.fill(); g.lineWidth = 1.5; g.strokeStyle = this.c.ground; g.stroke(); }
  text(t, x, y, align = 'left', weight = 400, color = 'soft') { const g = this.g; g.fillStyle = this.c[color]; g.font = `${weight} 14px ${css('--font')}`; g.textAlign = align; g.fillText(t, x, y); }
}

const mix = (a, b, f) => a && b ? [a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f] : (a || b);
class Replay extends Pitch {
  constructor(canvas, view, look, opts = {}) { super(canvas, view, look); this.o = opts; this.t = 0; this.hold = 0; this.playing = !still(); Replay.all.push(this); }
  load(clip) { this.clip = clip; this.end = clip.start + 20; this.t = this.playing ? 0 : this.end; this.hold = 0; this.draw(); }
  frame(list) { const k = Math.min(Math.floor(this.t), list.length - 1); return [list[k], list[Math.min(k + 1, list.length - 1)], this.t - k]; }
  trail(n, color) {
    const { g, clip } = this; if (this.t < clip.start) return;
    g.beginPath(); g.strokeStyle = color; g.lineWidth = this.o.trail || 2; g.lineCap = 'round';
    for (let k = clip.start; k <= Math.floor(this.t); k++) { const p = clip.pos[k][n]; if (p) g.lineTo(this.X(p[0]), this.Y(p[1])); }
    const [a, b, f] = this.frame(clip.pos), q = mix(a[n], b[n], f); if (q) g.lineTo(this.X(q[0]), this.Y(q[1]));
    g.stroke();
  }
  draw() {
    const { clip, c, g } = this; if (!clip || !c || !this.cv.clientWidth) return;
    this.clear();
    if (this.o.map?.()) this.cellsOf(clip.change, v => v > 0 ? c.attack : c.defence, v => Math.abs(v) < 3 ? 0 : Math.min(.75, Math.abs(v) / 60 + .1));
    this.lines();
    this.trail(clip.runner, this.o.runColor ? c.run : c.attack);
    if (this.o.ghosts) {
      clip.swapped.forEach(n => this.trail(n, c.defence));
      const k = Math.max(0, Math.min(1, (this.t - clip.start) / 20));
      if (this.t >= clip.start) clip.swapped.forEach((n, i) => {
        const s = clip.pos[clip.start][n], p = mix(s, clip.ghost[i], k), r = this.R;
        g.strokeStyle = c.ghost; g.lineWidth = 2; g.setLineDash([5, 4]); g.beginPath(); g.moveTo(this.X(s[0]), this.Y(s[1])); g.lineTo(this.X(p[0]), this.Y(p[1])); g.stroke(); g.setLineDash([]);
        g.fillStyle = c.ghost; g.fillRect(this.X(p[0]) - r * .9, this.Y(p[1]) - r * .9, r * 1.8, r * 1.8);
      });
    }
    const [a, b, f] = this.frame(clip.pos), seen = clip.seen[Math.round(this.t)];
    a.forEach((p, n) => { const q = mix(p, b[n], f); if (q) this.player(q, clip.attack[n] ? c.attack : c.defence, !!seen[n], n === clip.runner); });
    const [u, v, w] = this.frame(clip.ball), o = mix(u, v, w); if (o) this.ball(o);
    if (this.o.clock) { const s = (this.t - clip.start) / 10; this.text((s < 0 ? '\u2212' : '+') + Math.abs(s).toFixed(1) + ' s', this.X(51), this.Y(30), 'right', 600, 'ink'); this.text('Attack this way \u203a', this.X(-51), this.Y(30)); }
    this.o.onframe?.(this.t);
  }
  tick(ms) {
    if (!this.playing || !this.clip || !this.cv.clientWidth) return;
    const last = this.clip.pos.length - 1, was = this.t;
    if (this.hold > 0) { this.hold -= ms; return; }
    this.t += ms / 100;
    if (was < this.end && this.t >= this.end) { this.t = this.end; this.hold = this.o.pause || 1200; }
    if (this.t > last) { this.t = 0; }
    this.draw();
  }
  toggle(on) { this.playing = on; if (on) this.hold = 0; }
}
Replay.all = [];
let before = 0;
requestAnimationFrame(function loop(now) { const ms = Math.min(100, now - before); before = now; Replay.all.forEach(r => r.tick(ms)); requestAnimationFrame(loop); });
function playButton(id, replay) {
  const b = $(id), label = () => { b.textContent = replay.playing ? 'Pause' : 'Play'; };
  b.onclick = () => { replay.toggle(!replay.playing); label(); }; label(); return label;
}
const LOOK = { ground: '--panel', lines: '--rest', attack: '--a', defence: '--b', ghost: '--g', ink: '--ink', soft: '--muted', ball: '--ink' };

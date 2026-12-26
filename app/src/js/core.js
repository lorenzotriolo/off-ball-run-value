/* Helpers used by every page. */
const $ = id => document.getElementById(id);
const css = name => getComputedStyle(document.documentElement).getPropertyValue(name).trim();
const pc = x => Math.round(100 * x) + '%';
const minus = s => String(s).replace('-', '\u2212');
const signed = (x, d) => (x > 0 ? '+' : '') + minus(x.toFixed(d));
const fmt = (x, d) => x.toLocaleString('en', { minimumFractionDigits: d, maximumFractionDigits: d });
const esc = t => String(t).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const ordinal = n => n + (n % 100 > 10 && n % 100 < 14 ? 'th' : ['th', 'st', 'nd', 'rd'][n % 10] || 'th');
const median = a => { const s = [...a].sort((x, y) => x - y), k = s.length >> 1; return s.length % 2 ? s[k] : (s[k - 1] + s[k]) / 2; };
const still = () => matchMedia('(prefers-reduced-motion: reduce)').matches;

const ROLE = { 'All roles': 'All positions', 'Central Defender': 'Centre backs', 'Full Back': 'Full-backs', 'Midfield': 'Midfielders', 'Wide Attacker': 'Wingers', 'Center Forward': 'Centre forwards' };
const TYPE = { behind: 'In behind', run_ahead_of_the_ball: 'Ahead of the ball', cross_receiver: 'To attack a cross', overlap: 'Overlap', underlap: 'Underlap', support: 'Support', pulling_wide: 'Pulling wide', pulling_half_space: 'Into the half-space', coming_short: 'Coming short', dropping_off: 'Dropping off' };
const PHASE = { build_up: 'Build-up', create: 'Creating', finish: 'Finishing', transition: 'Transition', quick_break: 'Quick break', direct: 'Direct play', chaotic: 'Loose play', set_play: 'Set play' };
const TEAMS = LEAGUE.teams, TM = LEAGUE.metrics.map(([key, name, unit, digits, label]) => ({ key, name: TYPE[key] || name, unit, digits, label }));
const tm = key => TM.findIndex(m => m.key === key);
const shortTeam = full => TEAMS.find(t => t.full === full).name;

/* tooltips: any element with data-t, by pointer or by keyboard focus */
const tip = $('tip');
function showTip(node, x, y) {
  tip.hidden = !node;
  if (!node) return;
  tip.textContent = node.dataset.t;
  const b = tip.getBoundingClientRect();
  tip.style.left = Math.max(8, Math.min(x + 12, innerWidth - b.width - 8)) + 'px';
  tip.style.top = (y + 16 + b.height > innerHeight ? y - b.height - 10 : y + 16) + 'px';
}
document.addEventListener('pointermove', e => showTip(e.target.closest?.('[data-t]'), e.clientX, e.clientY));
document.addEventListener('focusin', e => { const n = e.target.closest?.('[data-t]'), b = n?.getBoundingClientRect(); showTip(n, b?.left, b?.bottom); });
document.addEventListener('keydown', e => { if (e.key === 'Escape') tip.hidden = true; });
document.addEventListener('scroll', () => { tip.hidden = true; }, { passive: true });

const options = (id, list) => { $(id).innerHTML = list.map(([v, t]) => `<option value="${esc(v)}">${esc(t)}</option>`).join(''); };
const rows = (head, body, cls = '') => `<div class="table"><table class="${cls}"><thead><tr>${head.map(h => `<th scope="col">${h}</th>`).join('')}</tr></thead><tbody>${body.map(r => `<tr${r.hi ? ' class="hi"' : ''}>${r.map((c, i) => i ? `<td>${c}</td>` : `<th scope="row">${c}</th>`).join('')}</tr>`).join('')}</tbody></table></div>`;
const PAGES = {};  // page id -> { draw(), show(argument) }

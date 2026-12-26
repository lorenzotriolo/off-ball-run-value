/* Pages: #teams, #players/12, #method/lab. Charts are drawn when their page opens and again when the width changes. */
{
  const TITLE = { home: 'Off-Ball Run Value', sprints: 'Sprints', teams: 'Teams', players: 'Players', runs: 'Single runs', research: 'Research', method: 'Method' };
  let page = '';
  const nav = document.querySelector('.site nav');
  const menu = on => { nav.classList.toggle('open', on); $('menu').setAttribute('aria-expanded', on); };
  function open(first) {
    const [id, arg] = location.hash.slice(1).split('/'), next = PAGES[id] ? id : 'home', moved = next !== page;
    page = next;
    if (moved) {
      Object.keys(PAGES).forEach(k => { $(`page-${k}`).hidden = k !== page; });
      document.body.classList.toggle('on-hero', page === 'home');
      document.querySelectorAll('.site nav a').forEach(a => { if (a.hash === '#' + page) a.setAttribute('aria-current', 'page'); else a.removeAttribute('aria-current'); });
      document.title = page === 'home' ? 'Off-Ball Run Value: what a run costs when no pass comes' : `${TITLE[page]}, Off-Ball Run Value`;
      menu(false); tip.hidden = true;
    }
    if (arg && page === 'players') PAGES.players.show(arg);
    PAGES[page].draw();
    if (moved && !first) $(`page-${page}`).querySelector('h1').focus({ preventScroll: true });
    if (moved || page === 'players') scrollTo(0, 0);
    if (arg && page === 'method') PAGES.method.show(arg);
  }
  $('menu').onclick = () => menu(!nav.classList.contains('open'));
  document.querySelector('.skip').onclick = e => { e.preventDefault(); const h = $(`page-${page}`).querySelector('h1'); h.focus(); };
  addEventListener('hashchange', () => open(false));
  let width = innerWidth, wait;
  addEventListener('resize', () => { if (innerWidth === width) return; width = innerWidth; clearTimeout(wait); wait = setTimeout(() => PAGES[page].draw(), 80); });
  matchMedia('(prefers-color-scheme: dark)').addEventListener('change', () => PAGES[page].draw());
  open(true);
  document.fonts?.ready.then(() => PAGES[page].draw());
}

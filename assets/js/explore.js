// Explore page: life-list growth (step line), sites map (Leaflet), families (bars).
// Vanilla JS + SVG; one series per chart, one hue (forest green). Hover = tooltip, click = species list/page.
(function () {
  const D = window.EXPLORE;
  if (!D) return;
  const NS = 'http://www.w3.org/2000/svg';
  const C = { ink: '#1C2420', ink2: '#4A544E', muted: '#6E7671', grid: '#E4DFD3', line: '#1F4D3A', accent: '#8A6400', surface: '#FFFFFF' };
  const tip = document.getElementById('tip');
  const scope = () => (window.getScope ? window.getScope() : document.documentElement.dataset.scope) || 'bn';
  const NAMES = Object.fromEntries(D.species.map(d => [d.slug, d.name]));
  // lifers for the current scope: Brunei uses Brunei lifer numbers/dates, World uses first sighting anywhere
  const lifers = () => scope() === 'world'
    ? D.species.map(d => ({ no: d.wno, name: d.name, slug: d.slug, date: d.wdate }))
    : D.species.filter(d => d.bn).map(d => ({ no: d.no, name: d.name, slug: d.slug, date: d.date }));
  function families() {
    const m = new Map();
    D.species.filter(d => scope() === 'world' || d.bn).forEach(d => {
      const f = m.get(d.family) || { family: d.family, sci: d.fsci, n: 0, tax: d.tax };
      f.n += 1; f.tax = Math.min(f.tax, d.tax); m.set(d.family, f);
    });
    return [...m.values()].sort((a, b) => b.n - a.n || a.tax - b.tax);
  }
  const months = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
  const fmt = iso => { const [y, m, d] = iso.split('-').map(Number); return `${d} ${months[m - 1]} ${y}`; };
  const el = (name, attrs, parent) => { const e = document.createElementNS(NS, name); for (const k in attrs) e.setAttribute(k, attrs[k]); if (parent) parent.appendChild(e); return e; };
  const text = (parent, x, y, str, attrs = {}) => { const t = el('text', Object.assign({ x, y, fill: C.muted, 'font-size': 12, 'font-family': 'Inter, system-ui, sans-serif' }, attrs), parent); t.textContent = str; return t; };
  function showTip(html, x, y) {
    tip.innerHTML = html; tip.hidden = false;
    const r = tip.getBoundingClientRect();
    let left = x + 14, top = y - r.height - 12;
    if (left + r.width > window.innerWidth - 8) left = x - r.width - 14;
    if (top < 8) top = y + 16;
    tip.style.left = left + 'px'; tip.style.top = top + 'px';
  }
  const hideTip = () => { tip.hidden = true; };

  // ------------------------------------------------------------ 1. growth
  function drawGrowth() {
    const host = document.getElementById('growth-chart');
    host.innerHTML = '';
    const W = host.clientWidth, H = Math.max(300, Math.min(420, W * 0.5));
    const narrow = W < 600;
    const m = { t: 24, r: narrow ? 16 : 28, b: 36, l: narrow ? 34 : 44 };
    const svg = el('svg', { viewBox: `0 0 ${W} ${H}`, width: W, height: H }, host);
    // plot in date order; cumulative count = position in date order (lifer numbers are not strictly chronological)
    const L = lifers().sort((a, b) => a.date.localeCompare(b.date) || a.no - b.no);
    const countAt = iso => L.filter(d => d.date <= iso).length;
    const t0 = Date.parse('2026-05-01'), t1 = Date.parse('2026-12-31');
    const day = iso => Date.parse(iso);
    const yMax = Math.ceil((L.length + 8) / 20) * 20;
    const x = t => m.l + (t - t0) / (t1 - t0) * (W - m.l - m.r);
    const y = v => H - m.b - v / yMax * (H - m.t - m.b);
    // grid + y axis
    for (let v = 0; v <= yMax; v += 20) {
      el('line', { x1: m.l, x2: W - m.r, y1: y(v), y2: y(v), stroke: C.grid, 'stroke-width': 1 }, svg);
      text(svg, m.l - 8, y(v) + 4, v, { 'text-anchor': 'end' });
    }
    // x axis months
    for (let mo = 4; mo <= 11; mo++) {
      if (narrow && mo % 2) continue;
      const t = Date.UTC(2026, mo, 1);
      text(svg, x(t), H - m.b + 20, months[mo], { 'text-anchor': 'middle' });
      el('line', { x1: x(t), x2: x(t), y1: H - m.b, y2: H - m.b + 5, stroke: C.grid }, svg);
    }
    // reference: started birding properly
    const tStart = day('2026-07-20');
    el('line', { x1: x(tStart), x2: x(tStart), y1: m.t, y2: H - m.b, stroke: C.muted, 'stroke-dasharray': '3 4', 'stroke-width': 1 }, svg);
    text(svg, x(tStart) - 6, m.t + 10, narrow ? 'From 20 Jul' : 'Birding properly from 20 Jul', { fill: C.ink2, 'text-anchor': narrow ? 'end' : 'start' });
    if (!narrow) svg.lastChild.setAttribute('x', x(tStart) + 6);
    // step path
    let dpath = `M${x(t0)},${y(0)}`;
    L.forEach((d, i) => { const xx = x(day(d.date)); dpath += ` H${xx} V${y(i + 1)}`; });
    dpath += ` H${x(Math.min(Date.now(), t1))}`;
    el('path', { d: dpath, fill: 'none', stroke: C.line, 'stroke-width': 2, 'stroke-linejoin': 'round' }, svg);
    // milestones (direct labels, selective)
    const maxNo = Math.max(...L.map(d => d.no));
    const marks = [1, 50, 100, maxNo].filter((v, i, a) => a.indexOf(v) === i);
    marks.forEach(n => {
      const d = L.find(e => e.no === n); if (!d) return;
      const cx = x(day(d.date)), cy = y(countAt(d.date));
      el('circle', { cx, cy, r: 5, fill: C.line, stroke: C.surface, 'stroke-width': 2 }, svg);
      const label = narrow ? `#${n}` : (n === 1 && scope() === 'bn' ? `#1 ${d.name} (spark bird)` : `#${n} ${d.name}`);
      const right = narrow ? (n !== maxNo && n !== 100) : cx < W * 0.6;
      text(svg, right ? cx + 10 : cx - 10, cy + (n === maxNo ? -10 : 16), label, { 'text-anchor': right ? 'start' : 'end', fill: C.ink, 'font-weight': 500 });
    });
    // hover layer
    const cross = el('line', { y1: m.t, y2: H - m.b, stroke: C.ink2, 'stroke-width': 1, opacity: 0 }, svg);
    const dot = el('circle', { r: 5, fill: C.accent, stroke: C.surface, 'stroke-width': 2, opacity: 0 }, svg);
    const hit = el('rect', { x: m.l, y: m.t, width: W - m.l - m.r, height: H - m.t - m.b, fill: 'transparent', style: 'cursor:pointer' }, svg);
    let current = null;
    function nearest(px) {
      let best = null, bd = Infinity;
      L.forEach((d, i) => { const dx = Math.abs(x(day(d.date)) - px); if (dx < bd || (dx === bd)) { bd = dx; best = i; } });
      return best;
    }
    hit.addEventListener('mousemove', ev => {
      const r = svg.getBoundingClientRect();
      const px = (ev.clientX - r.left) * (W / r.width);
      const i = nearest(px); current = L[i];
      // all lifers on that date
      const same = L.filter(d => d.date === current.date);
      const total = countAt(current.date);
      const cx = x(day(current.date)), cy = y(total);
      cross.setAttribute('x1', cx); cross.setAttribute('x2', cx); cross.setAttribute('opacity', 1);
      dot.setAttribute('cx', cx); dot.setAttribute('cy', cy); dot.setAttribute('opacity', 1);
      const list = same.slice(0, 6).map(d => `<div><b>#${d.no}</b> ${d.name}</div>`).join('') + (same.length > 6 ? `<div class="muted">+${same.length - 6} more</div>` : '');
      showTip(`<div class="tip-k">${fmt(current.date)} · total ${total}</div>${list}<div class="tip-hint">Click to open #${current.no}</div>`, ev.clientX, ev.clientY);
    });
    hit.addEventListener('mouseleave', () => { cross.setAttribute('opacity', 0); dot.setAttribute('opacity', 0); hideTip(); });
    // touch: first tap shows the tooltip, a second tap on the same point opens the species
    const touch = window.matchMedia('(hover: none)').matches;
    let armed = null;
    hit.addEventListener('click', ev => {
      if (touch) {
        hit.dispatchEvent(new MouseEvent('mousemove', { clientX: ev.clientX, clientY: ev.clientY }));
        if (armed !== current) { armed = current; return; }
      }
      if (current) location.href = `/species/${current.slug}/`;
    });
  }

  // ------------------------------------------------------------ 3. families
  function drawFamilies() {
    const host = document.getElementById('family-chart');
    host.innerHTML = '';
    const F = families().slice(0, 15);
    const W = host.clientWidth, rowH = 30, m = { t: 8, r: 40, b: 8, l: Math.min(250, W * 0.42) };
    const H = m.t + m.b + F.length * rowH;
    const svg = el('svg', { viewBox: `0 0 ${W} ${H}`, width: W, height: H }, host);
    const max = Math.max(...F.map(f => f.n));
    const x = v => m.l + v / max * (W - m.l - m.r);
    F.forEach((f, i) => {
      const yy = m.t + i * rowH;
      const g = el('g', { style: 'cursor:pointer', tabindex: 0, role: 'link', 'aria-label': `${f.family}: ${f.n} species` }, svg);
      el('rect', { x: 0, y: yy, width: W, height: rowH, fill: 'transparent' }, g);
      const maxChars = Math.floor((m.l - 12) / 6.6);
      const label = f.family.length > maxChars ? f.family.slice(0, maxChars - 1).replace(/[ ,]+$/, '') + '…' : f.family;
      text(g, m.l - 10, yy + rowH / 2 + 4, label, { 'text-anchor': 'end', fill: C.ink });
      const bw = Math.max(2, x(f.n) - m.l);
      // bar anchored to baseline, 4px rounded data-end
      el('path', { d: `M${m.l},${yy + 6} h${bw - 4} a4,4 0 0 1 4,4 v${rowH - 20} a4,4 0 0 1 -4,4 h${-(bw - 4)} z`, fill: C.line, class: 'bar' }, g);
      text(g, m.l + bw + 6, yy + rowH / 2 + 4, f.n, { fill: C.ink2 });
      const go = () => { location.href = `/species/?family=${encodeURIComponent(f.family)}`; };
      g.addEventListener('mousemove', ev => showTip(`<div class="tip-k">${f.family}</div><div><i>${f.sci}</i></div><div><b>${f.n}</b> species</div><div class="tip-hint">Click to list them</div>`, ev.clientX, ev.clientY));
      g.addEventListener('mouseleave', hideTip);
      g.addEventListener('click', go);
      g.addEventListener('keydown', ev => { if (ev.key === 'Enter') go(); });
    });
    el('line', { x1: m.l, x2: m.l, y1: m.t, y2: H - m.b, stroke: C.ink2, 'stroke-width': 1 }, svg);
  }

  // ------------------------------------------------------------ 2. map
  // Base map: OpenFreeMap "Liberty" vector style (OpenStreetMap data) through MapLibre GL,
  // with plain OpenStreetMap tiles as a fallback where WebGL is unavailable.
  // Scrolling over the map zooms it. The side panel lists every species recorded at the
  // sites inside the visible area, and updates as the map moves; clicking a circle shows one site.
  const SP = Object.fromEntries(D.species.map(d => [d.slug, d]));
  let map = null, layers = [], selected = null;
  const panel = () => document.getElementById('site-panel');
  const visibleSites = () => D.sites.filter(s => scope() === 'world' || s.bn);

  function addBase() {
    const osmAttr = '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors';
    try {
      const cv = document.createElement('canvas');
      const gl = cv.getContext('webgl2') || cv.getContext('webgl');
      if (!L.maplibreGL || !window.maplibregl || !gl) throw new Error('no webgl');
      const vector = L.maplibreGL({
        style: 'https://tiles.openfreemap.org/styles/liberty',
        attribution: '<a href="https://openfreemap.org" target="_blank" rel="noopener">OpenFreeMap</a> &copy; <a href="https://www.openmaptiles.org/" target="_blank" rel="noopener">OpenMapTiles</a> Data from ' + osmAttr
      }).addTo(map);
      // If the style never loads (service down, blocked network), swap to plain OSM tiles.
      const ml = vector.getMaplibreMap();
      let loaded = false, swapped = false;
      ml.once('load', () => { loaded = true; });
      ml.on('error', () => {
        if (loaded || swapped) return;
        swapped = true; map.removeLayer(vector);
        L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', { maxZoom: 18, attribution: osmAttr }).addTo(map).bringToBack();
      });
    } catch (e) {
      L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', { maxZoom: 18, attribution: osmAttr }).addTo(map);
    }
  }

  function thumb(d) {
    const box = document.createElement('span');
    box.className = 'site-thumb';
    if (d.img) {
      const im = document.createElement('img');
      im.src = d.img; im.alt = ''; im.loading = 'lazy';
      box.appendChild(im);
    } else {
      box.classList.add('site-thumb--mono');
      box.style.setProperty('--tint', d.tint);
      box.textContent = d.mono;
    }
    return box;
  }

  function renderList(title, sub, entries, back) {
    const p = panel();
    p.replaceChildren();
    if (back) {
      const bt = document.createElement('button');
      bt.type = 'button'; bt.className = 'site-back'; bt.textContent = '← Everything in view';
      bt.addEventListener('click', () => { selected = null; restyle(); renderView(); });
      p.appendChild(bt);
    }
    const k = document.createElement('p'); k.className = 'kicker'; k.textContent = back ? 'Site' : 'In this view';
    const h = document.createElement('h3'); h.textContent = title;
    const m = document.createElement('p'); m.className = 'muted'; m.textContent = sub;
    p.append(k, h, m);
    if (!entries.length) return;
    const ul = document.createElement('ul'); ul.className = 'site-list site-list--thumbs';
    entries.forEach(({ d, note }) => {
      const li = document.createElement('li');
      const a = document.createElement('a'); a.href = `/species/${d.slug}/`;
      const txt = document.createElement('span'); txt.className = 'site-name';
      const nm = document.createElement('span'); nm.textContent = d.name; txt.appendChild(nm);
      if (note) { const n = document.createElement('small'); n.textContent = note; txt.appendChild(n); }
      a.append(thumb(d), txt);
      li.appendChild(a); ul.appendChild(li);
    });
    p.appendChild(ul);
  }

  function renderView() {
    if (!map || selected) return;
    const bounds = map.getBounds();
    const inView = visibleSites().filter(s => bounds.contains([s.lat, s.lon]));
    const count = new Map();
    inView.forEach(s => s.species.forEach(slug => {
      if (!SP[slug] || (scope() !== 'world' && !SP[slug].bn)) return;
      count.set(slug, (count.get(slug) || 0) + 1);
    }));
    const entries = [...count.entries()]
      .map(([slug, n]) => ({ d: SP[slug], n }))
      .sort((x, y) => y.n - x.n || x.d.name.localeCompare(y.d.name))
      .map(({ d, n }) => ({ d, note: inView.length > 1 ? `${n} of ${inView.length} sites` : '' }));
    if (!inView.length) {
      renderList('No sites here', 'Zoom out or move the map to bring a circle into view.', [], false);
    } else {
      const cl = inView.reduce((t, s) => t + (s.cl || 0), 0);
      renderList(`${entries.length} species`, `Recorded at ${inView.length} site${inView.length === 1 ? '' : 's'} on ${cl} checklist${cl === 1 ? '' : 's'} in the area shown`, entries, false);
    }
  }

  function renderSite(s) {
    const entries = s.species.filter(slug => SP[slug] && (scope() === 'world' || SP[slug].bn))
      .map(slug => ({ d: SP[slug], note: '' }))
      .sort((x, y) => x.d.name.localeCompare(y.d.name));
    renderList(s.name, `${entries.length} species recorded on ${s.cl} checklist${s.cl === 1 ? '' : 's'}`, entries, true);
  }

  function restyle() {
    layers.forEach(l => l.setStyle({ fillColor: l._site === selected ? '#8A6400' : '#1F4D3A' }));
  }

  let moveTimer;
  // Full screen: the map and the species panel expand together. Uses the browser's
  // full-screen mode where it exists, and a fixed overlay where it does not (iPhone).
  function addFullscreen() {
    const wrap = document.querySelector('.map-wrap');
    const nativeFs = !!(wrap.requestFullscreen || wrap.webkitRequestFullscreen);
    const fsEl = () => document.fullscreenElement || document.webkitFullscreenElement;
    let btn;
    const sync = on => {
      wrap.classList.toggle('is-full', on);
      document.documentElement.classList.toggle('map-full-open', on);
      btn.title = on ? 'Exit full screen (Esc)' : 'Full screen';
      btn.setAttribute('aria-label', btn.title);
      btn.setAttribute('aria-pressed', on ? 'true' : 'false');
      btn.innerHTML = on
        ? '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 4v5H4M15 4v5h5M9 20v-5H4M15 20v-5h5"/></svg>'
        : '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5"/></svg>';
      setTimeout(() => { map.invalidateSize(); renderView(); }, 60);
    };
    const open = () => {
      sync(true);
      if (nativeFs) {
        const r = (wrap.requestFullscreen || wrap.webkitRequestFullscreen).call(wrap);
        if (r && r.catch) r.catch(() => {});
      }
    };
    const close = () => {
      if (fsEl()) (document.exitFullscreen || document.webkitExitFullscreen).call(document);
      sync(false);
    };
    const Ctl = L.Control.extend({
      options: { position: 'topleft' },
      onAdd() {
        const box = L.DomUtil.create('div', 'leaflet-bar map-fs');
        btn = L.DomUtil.create('a', '', box);
        btn.href = '#'; btn.setAttribute('role', 'button');
        L.DomEvent.disableClickPropagation(box);
        L.DomEvent.on(btn, 'click', e => { L.DomEvent.preventDefault(e); wrap.classList.contains('is-full') ? close() : open(); });
        return box;
      }
    });
    map.addControl(new Ctl());
    sync(false);
    ['fullscreenchange', 'webkitfullscreenchange'].forEach(ev =>
      document.addEventListener(ev, () => { if (!fsEl() && wrap.classList.contains('is-full')) sync(false); }));
    document.addEventListener('keydown', e => { if (e.key === 'Escape' && wrap.classList.contains('is-full')) close(); });
  }

  function drawMap() {
    if (!window.L) { setTimeout(drawMap, 100); return; }
    const S = visibleSites();
    if (!map) {
      map = L.map('site-map', { scrollWheelZoom: true, attributionControl: true });
      addBase();
      map.on('moveend zoomend', () => { clearTimeout(moveTimer); moveTimer = setTimeout(renderView, 120); });
      addFullscreen();
    }
    layers.forEach(l => l.remove()); layers = []; selected = null;
    const maxN = Math.max(...S.map(s => s.n));
    S.slice().sort((a, b) => b.n - a.n).forEach(s => {
      const c = L.circleMarker([s.lat, s.lon], {
        radius: 5 + 17 * Math.sqrt(s.n / maxN), color: '#FFFFFF', weight: 2,
        fillColor: '#1F4D3A', fillOpacity: 0.62
      }).addTo(map);
      c._site = s;
      c.bindTooltip(`<b>${s.name}</b><br>${s.n} species · ${s.cl} checklist${s.cl === 1 ? '' : 's'}`, { direction: 'top', offset: [0, -6] });
      c.on('click', () => { selected = s; restyle(); renderSite(s); });
      layers.push(c);
    });
    map.fitBounds(L.latLngBounds(S.map(s => [s.lat, s.lon])).pad(0.12));
    renderView();
  }

  drawGrowth(); drawFamilies(); drawMap();
  document.addEventListener('scopechange', () => { hideTip(); drawGrowth(); drawFamilies(); drawMap(); });
  let rt; window.addEventListener('resize', () => { clearTimeout(rt); rt = setTimeout(() => { drawGrowth(); drawFamilies(); }, 150); });
})();

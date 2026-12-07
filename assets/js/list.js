// Species list: search, family and IUCN filters, sort, profile toggle, Brunei/World scope.
// Works without JS (all cards render server-side).
(function () {
  const data = window.SPECIES || [];
  const grid = document.getElementById('grid');
  if (!grid) return;
  const cards = new Map();
  grid.querySelectorAll('.card').forEach(el => {
    const slug = el.getAttribute('href').split('/').filter(Boolean).pop();
    cards.set(slug, el);
  });
  const q = document.getElementById('q'), fam = document.getElementById('fam'),
        sort = document.getElementById('sort'), prof = document.getElementById('prof'),
        iucn = document.getElementById('iucn'),
        count = document.getElementById('count');
  const scope = () => (window.getScope ? window.getScope() : document.documentElement.dataset.scope) || 'bn';
  const norm = s => s.toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '');
  const num = d => scope() === 'world' ? d.wno : d.no;
  const sorters = {
    new: (a, b) => num(b) - num(a),
    old: (a, b) => num(a) - num(b),
    tax: (a, b) => a.tax - b.tax,
    az: (a, b) => a.common.localeCompare(b.common)
  };
  const THREAT = new Set(['CR', 'EN', 'VU']);
  const iucnMatch = (d, v) => !v || (v === 'threatened' ? THREAT.has(d.iucn) : d.iucn === v);
  // Keep a per-scope count in each IUCN option label, e.g. "Vulnerable (VU) · 4".
  const iucnBase = iucn ? [...iucn.options].map(o => o.textContent) : [];
  function labelIucn(pool) {
    if (!iucn) return;
    [...iucn.options].forEach((o, i) => {
      if (!o.value) return;
      const n = pool.filter(d => iucnMatch(d, o.value)).length;
      o.textContent = `${iucnBase[i]} · ${n}`;
      o.disabled = n === 0;
    });
  }
  function apply() {
    const term = norm(q.value.trim());
    const f = fam.value;
    const pool = data.filter(d => scope() === 'world' || d.bn);
    labelIucn(pool);
    const iv = iucn ? iucn.value : '';
    const rows = pool
      .filter(d => !term || norm(d.common + ' ' + d.sci + ' ' + d.family).includes(term))
      .filter(d => !f || d.family === f)
      .filter(d => iucnMatch(d, iv))
      .filter(d => !prof.checked || d.profile)
      .sort(sorters[sort.value]);
    const frag = document.createDocumentFragment();
    cards.forEach(el => { el.hidden = true; });
    rows.forEach(d => { const el = cards.get(d.slug); if (el) { el.hidden = false; frag.appendChild(el); } });
    grid.appendChild(frag);
    const where = scope() === 'world' ? 'worldwide' : 'in Brunei';
    count.textContent = rows.length === pool.length ? `Showing all ${pool.length} species ${where}`
      : `Showing ${rows.length} of ${pool.length} species ${where}`;
  }
  const params = new URLSearchParams(location.search);
  if (params.get('family')) fam.value = params.get('family');
  if (params.get('q')) q.value = params.get('q');
  if (iucn && params.get('iucn')) iucn.value = params.get('iucn');
  [q, fam, sort, prof, iucn].filter(Boolean).forEach(el => el.addEventListener('input', apply));
  document.addEventListener('scopechange', apply);
  apply();
})();

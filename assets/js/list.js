// Species list: search, family filter, sort, profile toggle. Works without JS (all cards render server-side).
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
        count = document.getElementById('count');
  const norm = s => s.toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '');
  const sorters = {
    new: (a, b) => b.no - a.no,
    old: (a, b) => a.no - b.no,
    tax: (a, b) => a.tax - b.tax,
    az: (a, b) => a.common.localeCompare(b.common)
  };
  function apply() {
    const term = norm(q.value.trim());
    const f = fam.value;
    const rows = data
      .filter(d => !term || norm(d.common + ' ' + d.sci + ' ' + d.family).includes(term))
      .filter(d => !f || d.family === f)
      .filter(d => !prof.checked || d.profile)
      .sort(sorters[sort.value]);
    const frag = document.createDocumentFragment();
    cards.forEach(el => { el.hidden = true; });
    rows.forEach(d => { const el = cards.get(d.slug); if (el) { el.hidden = false; frag.appendChild(el); } });
    grid.appendChild(frag);
    count.textContent = rows.length === data.length ? `Showing all ${data.length} species`
      : `Showing ${rows.length} of ${data.length} species`;
  }
  const params = new URLSearchParams(location.search);
  if (params.get('family')) fam.value = params.get('family');
  if (params.get('q')) q.value = params.get('q');
  [q, fam, sort, prof].forEach(el => el.addEventListener('input', apply));
  apply();
})();

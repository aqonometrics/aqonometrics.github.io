// Species photo gallery: scrollable strip + lightbox (keyboard, swipe, prev/next).
(function () {
  const sec = document.querySelector('.gallery');
  if (!sec) return;
  const track = sec.querySelector('.g-track');
  const links = [...track.querySelectorAll('a')];
  const step = () => Math.max(track.clientWidth * 0.8, 240);
  sec.querySelector('.g-prev').addEventListener('click', () => track.scrollBy({ left: -step(), behavior: 'smooth' }));
  sec.querySelector('.g-next').addEventListener('click', () => track.scrollBy({ left: step(), behavior: 'smooth' }));

  // lightbox
  const box = document.createElement('div');
  box.className = 'lb'; box.hidden = true;
  box.setAttribute('role', 'dialog'); box.setAttribute('aria-modal', 'true'); box.setAttribute('aria-label', 'Photo viewer');
  box.innerHTML = `<button type="button" class="lb-close" aria-label="Close">×</button>
    <button type="button" class="lb-prev" aria-label="Previous photo">‹</button>
    <figure class="lb-fig"><img alt=""><figcaption><span class="lb-count"></span><span class="lb-date"></span><span class="lb-credit">© Afiq Yahya</span></figcaption></figure>
    <button type="button" class="lb-next" aria-label="Next photo">›</button>`;
  document.body.appendChild(box);
  const img = box.querySelector('img'), count = box.querySelector('.lb-count'), date = box.querySelector('.lb-date');
  let i = 0, lastFocus = null;
  function show(n) {
    i = (n + links.length) % links.length;
    const a = links[i];
    img.src = a.href; img.alt = a.querySelector('img').alt;
    img.width = +a.dataset.w; img.height = +a.dataset.h;
    count.textContent = `${i + 1} / ${links.length}`;
    date.textContent = a.dataset.date || '';
    // preload neighbours
    [i + 1, i - 1].forEach(k => { const l = links[(k + links.length) % links.length]; if (l) new Image().src = l.href; });
  }
  function open(n) { lastFocus = document.activeElement; box.hidden = false; document.body.classList.add('lb-open'); show(n); box.querySelector('.lb-close').focus(); }
  function close() { box.hidden = true; document.body.classList.remove('lb-open'); img.removeAttribute('src'); if (lastFocus) lastFocus.focus(); }
  links.forEach((a, n) => a.addEventListener('click', ev => { ev.preventDefault(); open(n); }));
  box.querySelector('.lb-close').addEventListener('click', close);
  box.querySelector('.lb-prev').addEventListener('click', () => show(i - 1));
  box.querySelector('.lb-next').addEventListener('click', () => show(i + 1));
  box.addEventListener('click', ev => { if (ev.target === box) close(); });
  document.addEventListener('keydown', ev => {
    if (box.hidden) return;
    if (ev.key === 'Escape') close();
    else if (ev.key === 'ArrowRight') show(i + 1);
    else if (ev.key === 'ArrowLeft') show(i - 1);
  });
  let x0 = null;
  box.addEventListener('touchstart', ev => { x0 = ev.touches[0].clientX; }, { passive: true });
  box.addEventListener('touchend', ev => {
    if (x0 === null) return;
    const dx = ev.changedTouches[0].clientX - x0; x0 = null;
    if (Math.abs(dx) > 40) show(i + (dx < 0 ? 1 : -1));
  });
})();

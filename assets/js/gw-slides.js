// Goose Watch photo slideshow: arrows, dots, swipe and keys; advances every 6 s
// unless the reader prefers reduced motion, or is pointing at or focused on it.
(function () {
  const box = document.querySelector('.gw-show');
  if (!box) return;
  const slides = [...box.querySelectorAll('.gw-slide')];
  const dots = [...box.querySelectorAll('.gw-dot')];
  let i = 0, timer = null, held = false;
  const still = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  function show(n) {
    i = (n + slides.length) % slides.length;
    slides.forEach((s, k) => {
      const on = k === i;
      s.classList.toggle('is-on', on);
      if (on) s.removeAttribute('aria-hidden'); else s.setAttribute('aria-hidden', 'true');
    });
    dots.forEach((d, k) => { d.classList.toggle('is-on', k === i); d.setAttribute('aria-current', k === i ? 'true' : 'false'); });
    const next = slides[(i + 1) % slides.length].querySelector('img');
    if (next && next.loading === 'lazy') next.loading = 'eager';
  }
  function play() {
    clearInterval(timer);
    if (!still && !held && !document.hidden) timer = setInterval(() => show(i + 1), 6000);
  }
  const go = n => { show(n); play(); };

  box.querySelector('.gw-prev').addEventListener('click', () => go(i - 1));
  box.querySelector('.gw-next').addEventListener('click', () => go(i + 1));
  dots.forEach((d, k) => d.addEventListener('click', () => go(k)));
  box.tabIndex = 0;
  box.addEventListener('keydown', e => {
    if (e.key === 'ArrowLeft') { e.preventDefault(); go(i - 1); }
    if (e.key === 'ArrowRight') { e.preventDefault(); go(i + 1); }
  });
  const hold = v => () => { held = v; play(); };
  box.addEventListener('mouseenter', hold(true));
  box.addEventListener('mouseleave', hold(false));
  box.addEventListener('focusin', hold(true));
  box.addEventListener('focusout', e => { if (!box.contains(e.relatedTarget)) { held = false; play(); } });
  document.addEventListener('visibilitychange', play);

  let x0 = null;
  box.addEventListener('touchstart', e => { x0 = e.touches[0].clientX; }, { passive: true });
  box.addEventListener('touchend', e => {
    if (x0 === null) return;
    const dx = e.changedTouches[0].clientX - x0; x0 = null;
    if (Math.abs(dx) > 40) go(dx < 0 ? i + 1 : i - 1);
  }, { passive: true });

  show(0); play();
})();

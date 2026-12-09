// Discourage casual copying of photos: no right-click menu, drag-out or
// middle-click "open in new tab" on images, or on links that point to image files.
// This is a deterrent only; it cannot stop screenshots or the browser's developer tools.
(function () {
  const IMG_LINK = /\.(jpe?g|png|webp|gif|avif)(\?|#|$)/i;
  const guarded = t => {
    if (!(t instanceof Element)) return false;
    if (t.closest('img, picture, .card-media, .hero, .gallery, .g-item, .lightbox, .lotd-media, .sp-photo, figure')) return true;
    const a = t.closest('a[href]');
    return !!(a && IMG_LINK.test(a.getAttribute('href')));
  };
  document.addEventListener('contextmenu', e => { if (guarded(e.target)) e.preventDefault(); });
  document.addEventListener('dragstart', e => { if (guarded(e.target)) e.preventDefault(); });
  // Middle-click or Ctrl/Cmd/Shift-click on a link to a full-size photo would open it in a new tab.
  const blockNewTab = e => {
    const a = e.target instanceof Element && e.target.closest('a[href]');
    if (a && IMG_LINK.test(a.getAttribute('href')) && (e.button === 1 || e.ctrlKey || e.metaKey || e.shiftKey)) e.preventDefault();
  };
  document.addEventListener('auxclick', blockNewTab);
  document.addEventListener('click', blockNewTab, true);
})();

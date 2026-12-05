// Brunei / World switch. The choice lives on <html data-scope>, is remembered in localStorage,
// and is announced with a "scopechange" event so the list and Explore charts can redraw.
(function () {
  const root = document.documentElement;
  function sync() {
    document.querySelectorAll('[data-set-scope]').forEach(b =>
      b.setAttribute('aria-pressed', String(b.dataset.setScope === root.dataset.scope)));
  }
  function set(scope) {
    if (scope === root.dataset.scope) return;
    root.dataset.scope = scope;
    try { localStorage.setItem('scope', scope); } catch (e) {}
    const url = new URL(location.href);
    if (url.searchParams.has('scope')) { url.searchParams.set('scope', scope); history.replaceState(null, '', url); }
    sync();
    document.dispatchEvent(new CustomEvent('scopechange', { detail: scope }));
  }
  document.addEventListener('click', ev => {
    const b = ev.target.closest('[data-set-scope]');
    if (b) set(b.dataset.setScope);
  });
  window.getScope = () => root.dataset.scope || 'bn';
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', sync); else sync();
})();

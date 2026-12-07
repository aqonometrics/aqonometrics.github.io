// Lifer of the day: picks one species per day (Brunei time) from the list in #lotd-data.
// The list is already in a fixed shuffled order, so entry (day number mod n) runs
// through every species before any repeats. The page is built with today's pick;
// this script keeps it current on later days without a rebuild.
(function () {
  var el = document.getElementById('lotd-data');
  if (!el) return;
  var rows;
  try { rows = JSON.parse(el.textContent); } catch (e) { return; }

  var ymd = new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Brunei', year: 'numeric', month: '2-digit', day: '2-digit' })
    .format(new Date()).split('-').map(Number);
  var day = Math.floor(Date.UTC(ymd[0], ymd[1] - 1, ymd[2]) / 864e5);
  var months = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  function fmt(iso) {
    if (!iso) return '';
    var p = iso.split('-').map(Number);
    return p[2] + ' ' + months[p[1] - 1] + ' ' + p[0];
  }

  document.querySelectorAll('[data-lotd]').forEach(function (card) {
    var scope = card.getAttribute('data-lotd');
    var pool = scope === 'bn' ? rows.filter(function (r) { return r.bn; }) : rows;
    if (!pool.length) return;
    var r = pool[day % pool.length];
    var no = scope === 'bn' ? r.bn_no : r.w_no;
    var date = scope === 'bn' ? r.bn_date : r.w_date;
    var loc = scope === 'bn' ? r.bn_loc : r.w_loc;

    card.href = '/species/' + r.slug + '/';
    var media = card.querySelector('[data-lotd-media]');
    if (media) {
      media.replaceChildren();
      if (r.img) {
        var img = document.createElement('img');
        img.src = r.img; img.alt = r.name; img.loading = 'lazy';
        media.appendChild(img);
      } else {
        var m = document.createElement('span');
        m.className = 'mono'; m.style.setProperty('--tint', r.tint); m.textContent = r.mono;
        media.appendChild(m);
      }
    }
    var set = function (sel, text) { var n = card.querySelector(sel); if (n) n.textContent = text; };
    set('[data-lotd-name]', r.name);
    set('[data-lotd-sci]', r.sci);
    set('[data-lotd-family]', r.family);
    set('[data-lotd-meta]', (scope === 'bn' ? 'Brunei lifer' : 'Lifer') + ' #' + no + ' · first seen ' + fmt(date) +
      (loc ? ' at ' + loc : '') + (r.n ? ' · on ' + r.n + ' checklists' : ''));
  });
})();

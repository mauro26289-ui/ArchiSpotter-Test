/* "Sigue explorando" at the end of a monument page: the next monument of the same city and up to three
   others close by (any city), so the visit goes on without going back. Distances are straight lines. */
window.DimmiMore = (function () {
  var T = {
    es: {title: 'Sigue explorando', next: 'Siguiente en', near: 'Cerca de aquí', km: 'km', m: 'm'},
    en: {title: 'Keep exploring', next: 'Next in', near: 'Close by', km: 'km', m: 'm'},
    it: {title: 'Continua a esplorare', next: 'Prossimo a', near: 'Qui vicino', km: 'km', m: 'm'}};
  var NEAR_KM = 25, COLLECTIONS = ['wo', 'wm'];
  function lang() { return T[document.documentElement.lang] ? document.documentElement.lang : 'es'; }
  function coords() { return (window.ArchiSpotterMap && window.ArchiSpotterMap.coordinates) || window.ArchiSpotterMonumentCoordinates || {}; }
  function km(a, b) {
    var r = Math.PI / 180, dLat = (b[0] - a[0]) * r, dLng = (b[1] - a[1]) * r;
    var h = Math.sin(dLat / 2) * Math.sin(dLat / 2) + Math.cos(a[0] * r) * Math.cos(b[0] * r) * Math.sin(dLng / 2) * Math.sin(dLng / 2);
    return 12742 * Math.asin(Math.sqrt(h));
  }
  function distance(d, t) { return d < 1 ? Math.max(50, Math.round(d * 20) * 50) + ' ' + t.m : (d < 10 ? d.toFixed(1).replace('.', lang() === 'en' ? '.' : ',') : Math.round(d)) + ' ' + t.km; }
  function open(place, city, country) { if (window.ArchiSpotterMap && window.ArchiSpotterMap.openMonument) window.ArchiSpotterMap.openMonument(place, city, country); }
  function card(place, city, country, label, idx) {
    var c = document.createElement('button'); c.type = 'button'; c.className = 'more-card';
    var img = document.createElement('img'); img.alt = ''; img.loading = 'lazy'; img.decoding = 'async';
    if (window.ArchiSpotterPhotos) window.ArchiSpotterPhotos.apply(img, place, 400);
    var tx = document.createElement('span'); tx.className = 'more-text';
    var k = document.createElement('span'); k.className = 'more-kicker'; k.textContent = label;
    var n = document.createElement('span'); n.className = 'more-name'; n.textContent = place[idx] || place[0];
    tx.appendChild(k); tx.appendChild(n); c.appendChild(img); c.appendChild(tx);
    c.addEventListener('click', function () { open(place, city, country); });
    return c;
  }
  function update(place, city) {
    var box = document.getElementById('monument-more'); if (!box) return;
    box.replaceChildren(); box.hidden = true;
    var catalog = (window.ArchiSpotterData || {}).countryCitySamples || {}, t = T[lang()], idx = {es: 0, en: 1, it: 2}[lang()];
    var country = null, home = null;
    Object.keys(catalog).forEach(function (code) { if (COLLECTIONS.indexOf(code) < 0) catalog[code].forEach(function (c) { if (c[0] === city[0]) { country = code; home = c; } }); });
    if (!home) return;   // opened from a collection: the page of its own city has these links
    var list = [];
    var places = home[4] || [], at = places.indexOf(place);
    if (at < 0) places.forEach(function (p, i) { if (p[0] === place[0]) at = i; });
    if (places.length > 1 && at >= 0) { var nx = places[(at + 1) % places.length]; list.push(card(nx, home, country, t.next + ' ' + (home[idx] || home[0]), idx)); }
    var all = coords(), here = all[place[0]];
    if (here) {
      var near = [];
      Object.keys(catalog).forEach(function (code) {
        if (COLLECTIONS.indexOf(code) >= 0) return;
        catalog[code].forEach(function (c) { (c[4] || []).forEach(function (p) {
          if (p[0] === place[0] || (list.length && p === places[(at + 1) % places.length])) return;
          var pos = all[p[0]]; if (!pos) return;
          var d = km(here, pos); if (d <= NEAR_KM) near.push({p: p, c: c, code: code, d: d});
        }); });
      });
      near.sort(function (a, b) { return a.d - b.d; }).slice(0, 3).forEach(function (x) { list.push(card(x.p, x.c, x.code, t.near + ' · ' + distance(x.d, t), idx)); });
    }
    if (!list.length) return;
    var h = document.createElement('h3'); h.textContent = t.title; box.appendChild(h);
    var row = document.createElement('div'); row.className = 'more-row'; list.forEach(function (c) { row.appendChild(c); }); box.appendChild(row);
    box.hidden = false;
  }
  return {update: update};
})();

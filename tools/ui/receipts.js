/* Hit rate of the receipt reader: draws 24 invented receipts (12 English, 12 French) with different fonts, layouts and date styles, makes them look
   like phone photos (tilt, shadow, grain, soft focus) and reads each with GLOcr. Returns {n, items: [{want, text, sure, ms}]}; the texts are then judged with
   client_code/receipt_read.py by tools/testing/receipt_rate.py. Run it on a page of the app: window.__rr holds the running result. */
(async function () {
  let seed = window.RR_SEED || 7;
  const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647, pick = (a) => a[Math.floor(rnd() * a.length)];
  const M = { en: ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'], fr: ['janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet', 'août', 'septembre', 'octobre', 'novembre', 'décembre'] };
  const SHOPS = { en: ['HARBOUR HARDWARE', 'Northside Plumbing Supply', 'CITY PAINT & GLASS', 'Maple Locksmith', 'Bright Electric Co.', 'GREEN LAWN CARE'],
    fr: ['QUINCAILLERIE ROSEMONT', 'Plomberie Beaulieu', 'PEINTURE DU PLATEAU', 'Serrurerie Mont-Royal', 'Électricité Gagnon', 'DÉNEIGEMENT BORÉAL'] };
  const ITEMS = { en: ['Faucet cartridge', 'Paint white 3.78 L', 'Smoke alarm', 'Deadbolt', 'LED bulb x4', 'Caulking', 'Service call'], fr: ['Cartouche robinet', 'Peinture blanche 3,78 L', 'Avertisseur de fumée', 'Serrure', 'Ampoule DEL x4', 'Calfeutrant', 'Appel de service'] };
  const two = (n) => String(n).padStart(2, '0');
  function make(k) {
    const lang = k % 2 ? 'fr' : 'en', fr = lang === 'fr', y = 2026, m = 1 + Math.floor(rnd() * 12), d = 1 + Math.floor(rnd() * 28);
    const money = (v) => { const s = v.toFixed(2).split('.'), t = s[0].replace(/\B(?=(\d{3})+$)/g, fr ? ' ' : ','); return fr ? t + ',' + s[1] + (k % 4 === 1 ? ' $' : '') : (k % 4 === 0 ? '$' : '') + t + '.' + s[1]; };
    const style = Math.floor(k / 2) % 5;
    const date = [y + '-' + two(m) + '-' + two(d), fr ? d + ' ' + M.fr[m - 1] + ' ' + y : M.en[m - 1] + ' ' + d + ', ' + y, two(d) + '/' + two(m) + '/' + y, two(d) + '-' + M[lang][m - 1].slice(0, 4).toUpperCase() + '-' + y, y + '/' + two(m) + '/' + two(d)][style];
    const items = [], n = 2 + Math.floor(rnd() * 4);
    for (let i = 0; i < n; i++) items.push([pick(ITEMS[lang]), Math.round((4 + rnd() * (k % 6 === 0 ? 900 : 90)) * 100) / 100]);
    const sub = Math.round(items.reduce((s, i) => s + i[1], 0) * 100) / 100, t1 = Math.round(sub * 5) / 100, t2 = Math.round(sub * 9.975) / 100, total = Math.round((sub + t1 + t2) * 100) / 100, shop = SHOPS[lang][Math.floor(k / 2) % 6];
    const L = [[shop, '', 'h'], [fr ? '4120 rue Saint-Denis' : '4120 King Street', '', 'c'], [fr ? 'Montréal QC H2W 2M5' : 'Montréal QC H2W 2M5', '', 'c'], [(k % 3 ? 'Date: ' : '') + date + (k % 3 ? '' : '  14:' + two(10 + k)), '', 'l'], ['', '', 'l']];
    items.forEach((i) => L.push([i[0], money(i[1]), 'l']));
    L.push(['', '', 'l'], [fr ? 'SOUS-TOTAL' : 'SUBTOTAL', money(sub), 'l'], [fr ? 'TPS 5%' : 'GST 5%', money(t1), 'l'], [fr ? 'TVQ 9,975%' : 'QST 9.975%', money(t2), 'l'], ['TOTAL', money(total), 'b'], [k % 3 === 1 ? 'VISA **** 4821' : fr ? 'DÉBIT' : 'DEBIT', money(total), 'l'], ['', '', 'l'], [fr ? 'Merci de votre visite' : 'Thank you', '', 'c']);
    return { L, want: { lang, shop, date: y + '-' + two(m) + '-' + two(d), total } };
  }
  function paint(L, k) {
    const font = pick(['"Courier New", monospace', 'Consolas, monospace', 'Arial, sans-serif', '"Segoe UI", sans-serif']), px = 26, w = 620, h = L.length * 38 + 90, c = document.createElement('canvas'); c.width = w; c.height = h;
    const x = c.getContext('2d'); x.fillStyle = '#f7f5f0'; x.fillRect(0, 0, w, h); x.fillStyle = k % 5 === 3 ? '#6b6b70' : '#2b2b2e';
    L.forEach((l, i) => { const y = 60 + i * 38; x.font = (l[2] === 'h' ? 'bold 34px ' : l[2] === 'b' ? 'bold 30px ' : px + 'px ') + font; if (l[2] === 'h' || l[2] === 'c') { x.textAlign = 'center'; x.fillText(l[0], w / 2, y); } else { x.textAlign = 'left'; x.fillText(l[0], 36, y); x.textAlign = 'right'; x.fillText(l[1], w - 36, y); } });
    // the photo: a table, the slip a little turned, light from one side, grain, soft focus
    const W = w + 260, H = h + 260, p = document.createElement('canvas'); p.width = W; p.height = H; const g = p.getContext('2d', { willReadFrequently: true });
    g.fillStyle = pick(['#6d5540', '#39434a', '#8c8577']); g.fillRect(0, 0, W, H); g.save(); g.translate(W / 2, H / 2); g.rotate((rnd() * 10 - 5) * Math.PI / 180); g.filter = 'blur(' + (k % 4 === 2 ? 1.1 : 0.4) + 'px)'; g.drawImage(c, -w / 2, -h / 2); g.restore();
    const s = g.createLinearGradient(0, 0, W * (rnd() > 0.5 ? 1 : 0.3), H); s.addColorStop(0, 'rgba(0,0,0,0)'); s.addColorStop(1, 'rgba(0,0,0,' + (0.2 + rnd() * 0.35) + ')'); g.fillStyle = s; g.fillRect(0, 0, W, H);
    const im = g.getImageData(0, 0, W, H), a = 8 + rnd() * 16; for (let i = 0; i < im.data.length; i += 4) { const z = (rnd() - 0.5) * a; im.data[i] += z; im.data[i + 1] += z; im.data[i + 2] += z; } g.putImageData(im, 0, 0);
    return new Promise((ok) => p.toBlob(ok, 'image/jpeg', 0.8));
  }
  const out = window.__rr = { n: 24, items: [], done: false };
  try {
    for (let k = 0; k < out.n; k++) {
      const r = make(k), blob = await paint(r.L, k), t = performance.now(), q = await GLOcr.read(blob);
      out.items.push({ want: r.want, text: q.text, sure: q.sure, ms: Math.round(performance.now() - t) });
      if (k === 0) window.__rrBlob = blob;
    }
  } catch (e) { out.error = String(e && e.message || e); }
  out.done = true;
  return out.items.length;
})();

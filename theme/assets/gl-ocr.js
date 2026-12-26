/* gl-ocr.js: read the letters on a photo, on the person's own device (Components/ReceiptReader). The photo goes nowhere.
     GLOcr.read(blob, onStep)   photo -> {text, sure, angle}; onStep('load' | 'read' | 'turn', 0..1)
     GLOcr.stop()               drop the reader (it takes memory)
   Tesseract.js, Apache 2.0, from this app's own files (ocr-*, about 8 MB, loaded on the first photo only). The preparation
   (evening out shadows, straightening) comes from Fun To Plan's school-letter reader. client_code/receipt_read.py makes sense of the text. */
(function (root) {
  'use strict';
  var loading = null, here = root.document && document.currentScript && document.currentScript.src || '';
  function asset(name) { return (here ? here.replace(/gl-ocr\.js.*$/, '') : new URL('_/theme/', location.href.split('#')[0]).href) + name + '?v=1'; }
  function script(src) { return new Promise(function (ok, no) { var s = document.createElement('script'); s.src = src; s.onload = ok; s.onerror = function () { s.remove(); no(new Error('load')); }; document.head.appendChild(s); }); }
  function bytes(name) { return fetch(asset(name)).then(function (r) { if (!r.ok) throw new Error('load'); return r.arrayBuffer(); }).then(function (b) { return new Uint8Array(b); }); }
  var step = function () {};
  function engine() {
    if (!loading) loading = script(asset('ocr-main.min.js')).then(function () { return Promise.all([bytes('ocr-eng.gz'), bytes('ocr-fra.gz')]); }).then(function (d) {
      return root.Tesseract.createWorker([{ code: 'eng', data: d[0] }, { code: 'fra', data: d[1] }], 1, {
        workerPath: asset('ocr-worker.min.js'), corePath: asset('ocr-core.wasm.js').replace(/\?.*$/, ''), cacheMethod: 'none',
        logger: function (m) { if (m.status === 'recognizing text') step('read', m.progress); } });
    }).catch(function (e) { loading = null; throw e; });
    return loading;
  }
  function draw(src, w, h, turn) {
    var c = document.createElement('canvas'), r = turn * Math.PI / 180, cw = Math.abs(w * Math.cos(r)) + Math.abs(h * Math.sin(r)), ch = Math.abs(w * Math.sin(r)) + Math.abs(h * Math.cos(r));
    c.width = Math.round(cw); c.height = Math.round(ch);
    var x = c.getContext('2d', { willReadFrequently: true }); x.fillStyle = '#fff'; x.fillRect(0, 0, c.width, c.height);
    x.translate(c.width / 2, c.height / 2); x.rotate(r); x.drawImage(src, -w / 2, -h / 2, w, h); return c;
  }
  /* even out shadows and lamps: every spot is compared with the paper around it */
  function level(c) {
    var x = c.getContext('2d'), w = c.width, h = c.height, im = x.getImageData(0, 0, w, h), d = im.data, n = w * h, g = new Float32Array(n), i, s = 24;
    for (i = 0; i < n; i++) g[i] = d[i * 4] * 0.3 + d[i * 4 + 1] * 0.59 + d[i * 4 + 2] * 0.11;
    var bw = Math.ceil(w / s), bh = Math.ceil(h / s), bg = new Float32Array(bw * bh), bx, by;
    for (by = 0; by < bh; by++) for (bx = 0; bx < bw; bx++) {      // the paper's brightness in a tile: its 80th percentile
      var v = [];
      for (var yy = by * s; yy < Math.min(h, by * s + s); yy += 3) for (var xx = bx * s; xx < Math.min(w, bx * s + s); xx += 3) v.push(g[yy * w + xx]);
      v.sort(function (p, q) { return p - q; }); bg[by * bw + bx] = v[Math.floor(v.length * 0.8)] || 255;
    }
    var sm = new Float32Array(bg.length);
    for (by = 0; by < bh; by++) for (bx = 0; bx < bw; bx++) { var t = 0, k = 0, mx = 0; for (var a = -2; a <= 2; a++) for (var b = -2; b <= 2; b++) { var p = bg[(by + a) * bw + bx + b]; if (by + a >= 0 && by + a < bh && bx + b >= 0 && bx + b < bw) { t += p; k++; mx = Math.max(mx, p); } } sm[by * bw + bx] = (t / k + mx) / 2; }
    for (var y = 0; y < h; y++) for (var z = 0; z < w; z++) {
      var fx = Math.min(bw - 1.001, Math.max(0, z / s - 0.5)), fy = Math.min(bh - 1.001, Math.max(0, y / s - 0.5)), ix = fx | 0, iy = fy | 0, ux = fx - ix, uy = fy - iy, ix1 = Math.min(bw - 1, ix + 1), iy1 = Math.min(bh - 1, iy + 1);
      var q = (sm[iy * bw + ix] * (1 - ux) + sm[iy * bw + ix1] * ux) * (1 - uy) + (sm[iy1 * bw + ix] * (1 - ux) + sm[iy1 * bw + ix1] * ux) * uy;
      i = y * w + z; var o = Math.max(0, Math.min(255, ((g[i] / Math.max(12, q)) - 0.45) / 0.5 * 255));
      d[i * 4] = d[i * 4 + 1] = d[i * 4 + 2] = o;
    }
    x.putImageData(im, 0, 0); return c;
  }
  /* a dark photo is grainy: every point becomes the average of its neighbours before the paper is evened out */
  function calm(c) {
    var x = c.getContext('2d'), w = c.width, h = c.height, im = x.getImageData(0, 0, w, h), d = im.data, n = w * h, g = new Float32Array(n), i, sum = 0, rough = 0, k = 0;
    for (i = 0; i < n; i++) g[i] = d[i * 4] * 0.3 + d[i * 4 + 1] * 0.59 + d[i * 4 + 2] * 0.11;
    for (i = 1; i < n - 1; i += 7) { sum += g[i]; rough += Math.min(20, Math.abs(g[i] - (g[i - 1] + g[i + 1]) / 2)); k++; }
    if (rough / Math.max(1, sum) < 0.012) return c;
    var t = new Float32Array(n), y, z, pass = rough / sum > 0.03 ? 2 : 1;
    while (pass--) {
      for (y = 0; y < h; y++) for (z = 0; z < w; z++) { i = y * w + z; t[i] = (g[z ? i - 1 : i] + 2 * g[i] + g[z < w - 1 ? i + 1 : i]) / 4; }
      for (y = 0; y < h; y++) for (z = 0; z < w; z++) { i = y * w + z; g[i] = (t[y ? i - w : i] + 2 * t[i] + t[y < h - 1 ? i + w : i]) / 4; }
    }
    for (i = 0; i < n; i++) d[i * 4] = d[i * 4 + 1] = d[i * 4 + 2] = g[i];
    x.putImageData(im, 0, 0); return c;
  }
  /* a photo that is mostly noise can keep the reader busy for minutes: give up kindly */
  function soon(p) { return new Promise(function (ok, no) { var t = setTimeout(function () { stop(); no(new Error('slow')); }, 60000); p.then(function (v) { clearTimeout(t); ok(v); }, function (e) { clearTimeout(t); no(e); }); }); }
  /* how crooked: the angle whose rows alternate most sharply between text and gaps */
  function skew(c) {
    var w = 420, h = Math.max(1, Math.round(c.height * w / c.width)), t = document.createElement('canvas'); t.width = w; t.height = h;
    var x = t.getContext('2d', { willReadFrequently: true }); x.drawImage(c, 0, 0, w, h);
    var d = x.getImageData(0, 0, w, h).data, pts = [], i;
    for (i = 0; i < w * h; i++) if (d[i * 4] < 150) pts.push([i % w - w / 2, (i / w | 0) - h / 2]);
    if (pts.length < 60) return 0;
    if (pts.length > 14000) pts = pts.filter(function (p, k) { return k % Math.ceil(pts.length / 14000) === 0; });
    function score(a) { var s = Math.sin(a * Math.PI / 180), k = Math.cos(a * Math.PI / 180), rows = new Float32Array(1400), sum = 0; pts.forEach(function (p) { rows[Math.round(p[0] * s + p[1] * k) + 700]++; }); for (var r = 1; r < 1400; r++) { var q = rows[r] - rows[r - 1]; sum += q * q; } return sum; }
    var best = 0, top = score(0) * 1.02, a, v;
    for (a = -20; a <= 20; a += 1) { v = score(a); if (v > top) { top = v; best = a; } }
    var mid = best; for (a = mid - 0.9; a <= mid + 0.9; a += 0.3) { v = score(a); if (v > top) { top = v; best = a; } }
    return Math.abs(best) < 0.4 ? 0 : best;
  }
  async function read(blob, onStep) {
    step = onStep || function () {};
    var img; try { img = await createImageBitmap(blob, { imageOrientation: 'from-image' }); } catch (e) { throw new Error('photo'); }
    step('load', 0);
    var w = await engine(), long = Math.max(img.width, img.height), k = Math.min(2.2, 2300 / long); if (long < 500) k = 2.2;
    var ww = Math.round(img.width * k), hh = Math.round(img.height * k), best = null;
    async function go(turn, size) {
      size = size || 1;
      var c = level(calm(draw(img, ww * size, hh * size, turn))), s = skew(c);
      if (s) c = level(calm(draw(img, ww * size, hh * size, turn + s)));
      var r = await soon(w.recognize(c)), t = { text: r.data.text, sure: Math.round(r.data.confidence), angle: turn + s, words: (r.data.text.match(/\p{L}{3,}/gu) || []).length };
      if (!best || t.sure * Math.min(30, t.words) > best.sure * Math.min(30, best.words)) best = t;
      return t;
    }
    step('read', 0); await go(0);
    if (best.sure < 55 || best.words < 8) {        // maybe sideways or upside down: try that on a small copy first
      var first = best, turn = 0, top = 0;
      for (var t of [0, 90, 270, 180]) { step('turn', 0); best = null; var q = await go(t, 0.5), v = q.sure * Math.min(30, q.words); if (v > top * 1.15) { top = v; turn = t; } }
      best = first; if (turn) { step('read', 0); await go(turn); }
    }
    if (img.close) img.close();
    return best;
  }
  function stop() { var l = loading; loading = null; if (l) l.then(function (w) { w.terminate(); }).catch(function () {}); }

  root.GLOcr = { read: read, stop: stop };
})(window);

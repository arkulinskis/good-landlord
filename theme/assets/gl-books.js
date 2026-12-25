/* gl-books.js: files for the money pages (statement import, receipts, the year-end pack). Python calls it.
   GLBooks.pickText() / dropZone(el, cb)   a statement file's text ({name, text} or {error}); it is only read here, never uploaded
   GLBooks.pickReceipt()                   one photo (shrunk, its GPS data dropped) or PDF -> {file, name, type, size, preview} | {error} | null
   GLBooks.zip(items, name)                [{name, text | blob}] -> a .zip download, built in the browser (stored, not compressed) */
(function () {
  'use strict';
  function read(file) {
    if (!file) return Promise.resolve(null);
    if (file.size > 5e6) return Promise.resolve({ error: 'That file is over 5 MB. Download a shorter period from your bank.' });
    if (/\.(pdf|xlsx?|numbers|zip|png|jpe?g)$/i.test(file.name)) return Promise.resolve({ error: 'That is a ' + file.name.split('.').pop().toUpperCase() + ' file. In your bank\'s download screen choose CSV, OFX or QFX (Quicken).' });
    return file.arrayBuffer().then(function (b) {
      var text;
      try { text = new TextDecoder('utf-8', { fatal: true }).decode(b); } catch (e) { text = new TextDecoder('windows-1252').decode(b); }  // older bank exports
      return { name: file.name, text: text };
    }, function () { return { error: 'That file couldn\'t be opened.' }; });
  }
  function choose(accept) {
    return new Promise(function (ok) {
      var i = document.createElement('input'); i.type = 'file'; i.accept = accept; i.style.cssText = 'position:fixed;left:-9999px'; document.body.appendChild(i);
      function end(f) { i.remove(); ok(f); }
      i.addEventListener('cancel', function () { end(null); }); i.addEventListener('change', function () { end(i.files[0] || null); }); i.click();
    });
  }
  var CRC = null;
  function crc(u) {
    if (!CRC) { CRC = new Uint32Array(256); for (var n = 0; n < 256; n++) { var c = n; for (var k = 0; k < 8; k++) c = c & 1 ? 0xEDB88320 ^ (c >>> 1) : c >>> 1; CRC[n] = c >>> 0; } }
    var x = 0xFFFFFFFF; for (var i = 0; i < u.length; i++) x = CRC[(x ^ u[i]) & 255] ^ (x >>> 8); return (x ^ 0xFFFFFFFF) >>> 0;
  }
  function zip(items) {
    var enc = new TextEncoder(), now = new Date(), t = now.getHours() << 11 | now.getMinutes() << 5 | now.getSeconds() >> 1, d = (now.getFullYear() - 1980) << 9 | (now.getMonth() + 1) << 5 | now.getDate();
    return Promise.all(items.map(function (f) { return f.blob ? f.blob.arrayBuffer().then(function (b) { return new Uint8Array(b); }) : enc.encode(f.text); })).then(function (datas) {
      var out = [], dir = [], at = 0;
      items.forEach(function (f, i) {
        var u = datas[i], name = enc.encode(f.name), c = crc(u), h = new DataView(new ArrayBuffer(30)), e = new DataView(new ArrayBuffer(46));
        h.setUint32(0, 0x04034b50, true); h.setUint16(4, 20, true); h.setUint16(6, 0x800, true); h.setUint16(10, t, true); h.setUint16(12, d, true);
        h.setUint32(14, c, true); h.setUint32(18, u.length, true); h.setUint32(22, u.length, true); h.setUint16(26, name.length, true);
        e.setUint32(0, 0x02014b50, true); e.setUint16(4, 20, true); e.setUint16(6, 20, true); e.setUint16(8, 0x800, true); e.setUint16(12, t, true); e.setUint16(14, d, true);
        e.setUint32(16, c, true); e.setUint32(20, u.length, true); e.setUint32(24, u.length, true); e.setUint16(28, name.length, true); e.setUint32(42, at, true);
        out.push(h.buffer, name, u); dir.push(e.buffer, name); at += 30 + name.length + u.length;
      });
      var size = dir.reduce(function (s, x) { return s + (x.byteLength || x.length); }, 0), z = new DataView(new ArrayBuffer(22));
      z.setUint32(0, 0x06054b50, true); z.setUint16(8, items.length, true); z.setUint16(10, items.length, true); z.setUint32(12, size, true); z.setUint32(16, at, true);
      return new Blob(out.concat(dir, [z.buffer]), { type: 'application/zip' });
    });
  }
  window.GLBooks = {
    pickText: function () { return choose('.csv,.txt,.tsv,.ofx,.qfx,.qbo,text/csv').then(read); },
    dropZone: function (el, cb) {
      ['dragenter', 'dragover'].forEach(function (n) { el.addEventListener(n, function (e) { e.preventDefault(); el.classList.add('over'); }); });
      ['dragleave', 'drop'].forEach(function (n) { el.addEventListener(n, function (e) { e.preventDefault(); el.classList.remove('over'); }); });
      el.addEventListener('drop', function (e) { read(e.dataTransfer.files[0]).then(function (r) { if (r) cb(r); }); });
    },
    pickReceipt: function () {
      return choose('image/*,application/pdf').then(function (f) {
        if (!f) return null;
        if (f.type === 'application/pdf' || /\.pdf$/i.test(f.name)) {
          return f.size > 4e6 ? { error: 'That PDF is over 4 MB.' } : { file: new File([f], f.name, { type: 'application/pdf' }), name: f.name, type: 'application/pdf', size: f.size, preview: '' };
        }
        return GLPhotos.shrink(f).then(function (p) {
          var name = f.name.replace(/\.\w+$/, '') + '.jpg';
          return { file: new File([p.blob], name, { type: 'image/jpeg' }), name: name, type: 'image/jpeg', size: p.size, preview: p.preview };
        }, function () { return { error: 'That file couldn\'t be opened. Try a JPEG, PNG or PDF.' }; });
      });
    },
    zip: function (items, name) {
      return zip(items).then(function (b) {
        window.GLBooks.last = b; var a = document.createElement('a'); a.href = URL.createObjectURL(b); a.download = name; document.body.appendChild(a); a.click(); a.remove();
        setTimeout(function () { URL.revokeObjectURL(a.href); }, 60000); return b.size;
      });
    }
  };
})();

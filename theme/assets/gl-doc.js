/* gl-doc.js: print one sheet, share a text, and a calendar file. Python calls it.
     GLDoc.print(html, title)    prints only this sheet, black on white whatever the app's theme (a hidden frame)
     GLDoc.share(title, text)    the phone's own share sheet -> 'shared' | 'copied' | '' (closed, or nothing possible)
     GLDoc.copy(text)            -> true | false
     GLDoc.ics(events, name)     [{uid, day, title, note, before}] -> a .ics download with an alert `before` days ahead */
(function () {
  'use strict';
  var CSS = '@page{margin:18mm}*{box-sizing:border-box}html{color-scheme:light}body{font:11pt/1.45 Georgia,"Times New Roman",serif;color:#000;background:#fff;margin:0}h1{font-size:16pt;margin:0 0 8pt}h2{font-size:12pt;margin:14pt 0 4pt}' +
    'p{margin:0 0 7pt}.small{font-size:9pt}.must{font-size:9pt;margin-bottom:4pt}.sign{margin-top:16pt}table{width:100%;border-collapse:collapse}td,th{padding:4pt 0;border-bottom:1px solid #999;text-align:left}td.n,th.n{text-align:right}.mark{border:1.5pt solid #000;padding:4pt 8pt;font-weight:bold}';
  function copy(t) {
    function old() { var a = document.createElement('textarea'); a.value = t; a.style.cssText = 'position:fixed;top:0;opacity:0'; (document.querySelector('.modal.in, .anvil-modal, body') || document.body).appendChild(a); a.select(); var ok = false; try { ok = document.execCommand('copy'); } catch (e) {} a.remove(); return ok; }
    return navigator.clipboard && navigator.clipboard.writeText ? navigator.clipboard.writeText(t).then(function () { return true; }, old) : Promise.resolve(old());
  }
  function esc(s) { return String(s || '').replace(/\\/g, '\\\\').replace(/;/g, '\\;').replace(/,/g, '\\,').replace(/\n/g, '\\n'); }
  function fold(line) { var out = '', n = 0; for (var ch of line) { var b = new TextEncoder().encode(ch).length; if (n + b > 73) { out += '\r\n '; n = 1; } out += ch; n += b; } return out; }
  window.GLDoc = {
    print: function (html, title) {
      var f = document.createElement('iframe'); f.setAttribute('aria-hidden', 'true'); f.style.cssText = 'position:fixed;right:0;bottom:0;width:0;height:0;border:0'; document.body.appendChild(f);
      var d = f.contentDocument; d.open(); d.write('<!doctype html><html lang="fr"><meta charset="utf-8"><title></title><style>' + CSS + '</style><body>' + html + '</body></html>'); d.close(); d.title = title || 'Good Landlord';
      window.GLDoc.last = d.documentElement.outerHTML;
      setTimeout(function () { if (!window.GLDoc.dry) { f.contentWindow.focus(); f.contentWindow.print(); } setTimeout(function () { f.remove(); }, 60000); }, 60);
    },
    copy: copy,
    share: function (title, text) {
      if (navigator.share) return navigator.share({ title: title, text: text }).then(function () { return 'shared'; }, function (e) { return e && e.name === 'AbortError' ? '' : copy(text).then(function (k) { return k ? 'copied' : ''; }); });
      return copy(text).then(function (k) { return k ? 'copied' : ''; });
    },
    ics: function (events, name) {
      var now = new Date().toISOString().replace(/[-:]|\.\d+/g, ''), out = ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//Good Landlord//Dates//EN', 'CALSCALE:GREGORIAN'];
      events.forEach(function (e) {
        var a = e.day.replace(/-/g, ''), b = new Date(e.day + 'T00:00:00Z'); b.setUTCDate(b.getUTCDate() + 1);
        out.push('BEGIN:VEVENT', 'UID:' + esc(e.uid) + '@goodlandlord', 'DTSTAMP:' + now, 'DTSTART;VALUE=DATE:' + a, 'DTEND;VALUE=DATE:' + b.toISOString().slice(0, 10).replace(/-/g, ''), 'SUMMARY:' + esc(e.title));
        if (e.note) out.push('DESCRIPTION:' + esc(e.note));
        out.push('BEGIN:VALARM', 'ACTION:DISPLAY', 'DESCRIPTION:' + esc(e.title), 'TRIGGER:-P' + (e.before || 7) + 'D', 'END:VALARM', 'END:VEVENT');
      });
      out.push('END:VCALENDAR'); var text = out.map(fold).join('\r\n') + '\r\n'; window.GLDoc.lastIcs = text; window.GL.download(name, text, 'text/calendar;charset=utf-8'); return events.length;
    }
  };
})();

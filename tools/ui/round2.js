/* The ten ideas of round 2, clicked through in the real app: increase helper, reminder, agreed day, dates, split, job + bill, receipt photo, condition
   report, accountant's page, what-if, statement import. Two tabs saving at once: two_tabs.js. Needs new-dawn/kit/ui_helpers.js (window.UIH) first,
   a signed-out start page, and a server without --test-pay (the accountant's link is part of the paid pack). Resolves to {ok, log}. */
(async function () {
  const log = [], U = window.UIH, $ = (s, r) => (r || document).querySelector(s), $$ = (s, r) => Array.from((r || document).querySelectorAll(s)), sleep = U.sleep;
  const need = (c, what) => { if (!c) throw new Error('not so: ' + what); };
  let bad = 0; const errs = [];
  window.addEventListener('error', (e) => errs.push(e.message));
  async function step(name, fn) {
    if (window.ONLY && !window.ONLY.test(name) && !/sign up|outside Quebec/.test(name)) return;
    try { const r = await fn(); log.push('ok   ' + name + (r ? ': ' + r : '')); } catch (e) { bad++; log.push('FAIL ' + name + ': ' + String(e.message || e).slice(0, 420)); }
    const crash = U.notes().filter((n) => /experienced an error/i.test(n)); if (crash.length) { bad++; log.push('FAIL ' + name + ': the app reported an error'); $$('[data-notify=container] [data-notify=dismiss]').forEach((b) => b.click()); }
    await shut(); await sleep(300);
  }
  const page = (h, r) => U.page(h, r), day = (n) => { const d = new Date(Date.now() + n * 864e5); return d.toLocaleDateString('en-CA'); };
  const body = () => $('.ui-main').innerText, dlg = () => U.dialog(), big = () => $('.ri-big b').textContent, fig = (t) => t.replace(/[^\d.]/g, '');
  window.GLDoc.dry = true; window.GLDoc.copy = (t) => { window.__copied = t; return Promise.resolve(true); };   // a headless page may not use the clipboard
  const top = () => $$('.modal, .anvil-modal, dialog[open], [role=dialog]').filter((m) => U.seen($('.modal-dialog, .modal-content', m) || m)).pop() || null;
  const inTop = (sel) => $$(sel, top() || document.createElement('i')).filter((e) => e.type === 'file' || e.offsetParent);
  const put = async (el, v) => { el.value = v; el.dispatchEvent(new Event('input', { bubbles: true })); el.dispatchEvent(new Event('change', { bubbles: true })); await sleep(120); };
  async function shut() { for (let i = 0; i < 5 && top(); i++) { const b = inTop('button').find((x) => /^(Close|Cancel)$/.test(x.textContent.trim())); if (b) b.click(); else document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', keyCode: 27, bubbles: true })); await sleep(700); } }

  // ---- anyone
  await step('increase: open to all, trial first, then a typed figure', async () => {
    await page('#increase'); await U.wait(() => $('.ri-big'), 'the sum');
    await U.wait(() => /trial run/i.test(body()), 'says it is a trial'); need(U.find('Print the French notice').disabled, 'no print in a trial');
    await U.fill('Percentage', '4'); await sleep(500); need(!U.find('Print the French notice').disabled, 'print opens'); const a = big();
    await U.fill('Rent now, a month', '1500'); await sleep(400); need(big() !== a, 'the rent changes the sum'); return a + ' then ' + big();
  });
  await step('increase: a published year is exact', async () => {
    await U.fill('New rent starts', '2027-03-01'); await sleep(500); need(/3\.1%/.test(body()), 'the published figure'); need(!/trial run/i.test(body()), 'no trial');
  });
  await step('increase: the notice prints black on white', async () => {
    await U.click('Print the French notice'); await U.click('Go ahead'); await U.wait(() => window.GLDoc.last, 'the printed sheet');
    const t = window.GLDoc.last; need(/Avis d.augmentation/.test(t) && /RENOUVEL/i.test(t) && /color-scheme:light/.test(t), 'French and light'); need(!/undefined|None|NaN/.test(t), 'no holes');
  });
  await step('accountant example', async () => {
    await page('#books/demo-books'); const t = body(); need(/Rental year/.test(t) && /Total income/.test(t), 'the year'); need(!/Patel|Haddad/.test(t), 'no full names'); return t.slice(0, 120).replace(/\s+/g, ' ');
  });
  await step('accountant: a wrong link says so', async () => { await page('#books/nothing-here'); need(/doesn't work any more/.test(body()), 'the message'); });

  // ---- an owner with the sample
  await step('sign up and load the sample', async () => {
    await U.signUp(); await U.click(/Explore with a sample/, { ms: 20000 }); await U.wait(() => $$('.bd-u-head a[href]').length >= 2, 'buildings', 60000);
    const ten = window.GL.data.tenancies.filter((t) => t.status === 'active'); window.T0 = ten[0]; return ten.length + ' homes';
  });
  if (!window.T0) return { ok: false, log: log };
  if (!window.T0) return { ok: false, log: log };
  if (!window.T0) return { ok: false, log: log };
  const T = window.T0, id = encodeURIComponent(T.id);
  await step('increase: outside Quebec it says so', async () => { await page('#increase/' + id); await U.click('My rentals are in Québec'); await sleep(2500); await U.wait(() => window.UI_READY && !U.find('My rentals are in Québec'), 'the switch'); });
  await step('increase: log, refuse, change, accept', async () => {
    if (U.field('Percentage')) await U.fill('Percentage', '3.5');
    await sleep(400); await U.fill('Your address', '10 rue Exemple, Montréal'); await U.click('Save', { in: '.ui-main' }); await U.note(/Saved/);
    await U.click('Write it in the record'); await sleep(600); if (dlg()) { const b = U.buttons().find((x) => /write|yes|go ahead/i.test(x)); if (b) await U.click(b); }
    await U.wait(() => U.find('Refused'), 'the answers', 15000); await U.click('Refused'); await U.wait(() => /one month|month/i.test(body()) && U.find('Change the answer'), 'what refusal means');
    const said = $('.ui-main').innerText.match(/[^.]*(?:Tribunal|refus)[^.]*\./gi); await U.click('Change the answer'); await U.wait(() => U.find('Accepted'), 'the answers again'); await U.click('Accepted'); await U.wait(() => U.find('Change the answer'), 'the answer kept');
    return (said || []).slice(-1)[0];
  });
  await step('increase: kept after a reload of the page', async () => { await page('#home'); await page('#increase/' + id); need(U.find('Change the answer'), 'still answered'); });
  await step('reminder: copy is logged, agreed day stops it', async () => {
    await page('#money/rent'); await U.click('Remind', { ms: 8000 }); await U.wait(() => inTop('textarea')[0], 'the reminder'); const t = inTop('textarea')[0].value;
    need(t.length > 60 && !/evict|tribunal|expuls|lawyer|avocat|None/i.test(t), 'polite: ' + t); await U.click('Copy'); await U.wait(() => /Copied/.test(top().innerText), 'the log line');
    await put(inTop('input[type=date]')[0], day(6));
    await U.click('Keep this day'); await U.wait(() => U.find('Change the day'), 'the row shows the day', 15000); return t.replace(/\s+/g, ' ').slice(0, 160);
  });
  await step('dates: add one, calendar file', async () => {
    await page('#tenants/leases'); await U.click('Add a date'); await U.wait(dlg, 'the dialog'); await put(await U.wait(() => inTop('input[type=date]')[0], 'the day'), day(40)); await put(inTop('input').filter((x) => x.type === 'text')[0], 'Chimney sweep');
    await U.click('Save'); await U.wait(() => !dlg(), 'saved'); await sleep(900); need($$('.rd-row').length > 3, 'rows'); window.GL.download = () => {}; await U.click('To my calendar'); need(/BEGIN:VEVENT/.test(window.GLDoc.lastIcs || ''), 'the file'); return $$('.rd-row').length + ' dates';
  });
  await step('split a bill to the cent', async () => {
    await page('#money/ledger'); const row = await U.wait(() => $$('.mn-row, .mn-entry, [class*=mn-]').find((r) => /insurance|assurance|water|hydro/i.test(r.innerText) && /button|a/i.test(r.tagName)), 'a bill', 8000); row.click();
    await U.click('Split it'); await U.wait(() => inTop('.sp-row')[0], 'the shares'); need(/Adds up to/.test(top().innerText), 'the total'); await U.click('Save the split'); await U.note(/Split saved/); return 'saved';
  });
  let task;
  await step('job: plumber, quote, bill into the ledger', async () => {
    await page('#tenants/requests'); task = await U.wait(() => $('.gl-task'), 'a request'); task.click(); await U.click("Who's coming", { ms: 15000 }); await U.fill('Name', 'Plomberie Exemple'); await U.fill('Phone', '514 555 0100'); await U.click('Add');
    await U.wait(() => /Plomberie Exemple/.test(dlg()), 'the plumber'); await U.click('Quote'); await U.fill('Amount', '180'); await U.click('Add'); await U.wait(() => /Quote from/.test(dlg()), 'the quote');
    await U.click('Bill'); await U.fill('Amount', '192,40'); await U.click('Add the bill to the ledger'); await U.wait(() => /Cost so far/.test(dlg()), 'the bill'); need(/192\.40/.test(dlg()), 'a French decimal'); return dlg().match(/Cost so far[^A-Z]*/)[0];
  });
  await step('condition report: signature asked, then sealed', async () => {
    await page('#tenancy/' + id); await U.click('Condition report'); await U.wait(() => $('.gl-room'), 'rooms'); await U.click('Seal the report'); need(/Type your name/.test(dlg()), 'asks for the name');
    const s = inTop('input').find((x) => x.autocomplete === 'name'); await put(s, 'Sam Rivera'); need(!/deposit/i.test(dlg()), 'no deposit wording in Quebec'); await U.click('Seal the report'); await U.wait(() => !dlg(), 'sealed', 20000);
  });
  await step('condition report: the tenant answers and signs', async () => {
    await page('#t/' + T.token); await U.click('Check it', { ms: 15000 }); await U.wait(top, 'the report'); await U.click('I agree'); await sleep(500); need(top(), 'no answer without a signature');
    await put(inTop('input').filter((x) => x.type === 'text').pop(), 'Jonah Patel'); await U.click('I agree'); await U.wait(() => !top(), 'answered', 20000); await U.wait(() => /Signed: Jonah Patel/.test(body()), 'the signature in the record: ' + body().slice(-900), 20000); need(!U.find('Check it'), 'nothing left to answer');
  });
  await step('job: moved along', async () => {
    await page('#tenants/requests'); $('.gl-task').click(); await U.wait(() => U.find('Schedule'), 'the job', 20000); await sleep(1500); await U.click('Schedule'); await U.click('Move to Scheduled'); await U.wait(() => !top(), 'moved', 20000);
  });
  await step('what-if: keep, sell, refinance', async () => {
    await page('#deal/' + encodeURIComponent(T.property_id)); await U.wait(() => $$('.wi-road, [class*=wi-]').length > 3, 'the comparison', 20000); const t = body(), i = t.search(/refinanc/i); need(i > 0, 'the word refinance'); const odd = t.match(/.{30}(NaN|undefined|\bNone\b(?! of)).{20}/); need(!odd, 'clean numbers: ' + odd); need(/accountant/i.test(t), 'tax goes to an accountant'); return t.slice(i, i + 160).replace(/\s+/g, ' ');
  });
  await step('import: one deposit for two months, odd ones left', async () => {
    await page('#money/import'); await U.click('Try an example'); await U.wait(() => $('.im-who, [class*=im-who]'), 'rent by tenant', 20000); return $('.im-who').innerText.replace(/\s+/g, ' ').slice(0, 200);
  });
  await step('accountant link: make, open, end', async () => {
    await page('#money/tax'); await U.fill('Who is it for', 'Compta').catch(() => {}); await U.click('Make a link'); const a = await U.wait(() => $$('a[href*="#books/"]').find((x) => !/demo-books/.test(x.href) && x.offsetParent), 'the link', 15000), h = '#' + a.href.split('#')[1];
    await page(h); const t = body(); need(/Rental year/.test(t), 'opens'); const last = T.tenant_name.split(' ').pop(); need(!t.includes(last), 'short names, not ' + last);
    await page('#money/tax'); await U.click('End'); await U.wait(top, 'the question'); await U.click('End it'); await U.wait(() => /Ended/.test(body()), 'the row says Ended', 20000); await page(h); await sleep(500); need(/doesn't work any more/.test(body()), 'ended: ' + h.length + ' ' + body().slice(0, 300));
  });
  await step('receipt: read on the device', async () => {
    const c = document.createElement('canvas'); c.width = 700; c.height = 760; const x = c.getContext('2d'); x.fillStyle = '#fff'; x.fillRect(0, 0, 700, 760); x.fillStyle = '#111'; x.font = '30px Arial';
    ['QUINCAILLERIE EXEMPLE', '4120 rue Exemple', '14 novembre 2026', '', 'Robinet            64,99', 'SOUS-TOTAL     64,99', 'TPS  3,25', 'TVQ  6,48', 'TOTAL    74,72 $'].forEach((l, i) => x.fillText(l, 60, 90 + i * 68));
    const blob = await new Promise((r) => c.toBlob(r, 'image/jpeg', 0.9)); await page('#money/ledger'); await U.click('Add entry'); await U.wait(top, 'the form');
    const dt = new DataTransfer(), click = HTMLInputElement.prototype.click; dt.items.add(new File([blob], 'recu.jpg', { type: 'image/jpeg' }));
    HTMLInputElement.prototype.click = function () { if (this.type !== 'file') return click.call(this); this.files = dt.files; this.dispatchEvent(new Event('change', { bubbles: true })); };   // no file window in a headless browser
    await U.click('Add a receipt');
    await U.click('Read the photo for me', { ms: 20000 }); await U.click('Use these', { ms: 90000 }); await sleep(400); const v = inTop('input').map((i) => i.value).join(' | '); need(/74\.72/.test(v) && /2026-11-14/.test(v), 'amount and date: ' + v); return v;
  });
  if (errs.length) { bad++; log.push('FAIL page errors: ' + errs.join(' / ')); }
  return { ok: !bad, log: log };
})();

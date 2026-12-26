/* Two browsers, one account, one repair job, saving in the same second: both notes must be kept (Planner.change is one step). Three drive.mjs
   runs with window.MAIL set: first window.WHO = 'make' (the account and its sample), then 'one' and 'two' together with the same window.AT
   (milliseconds, a few minutes ahead). Needs new-dawn/kit/ui_helpers.js. Resolves to {ok, late, notes}. */
(async function () {
  const U = window.UIH, who = window.WHO, mail = window.MAIL, pw = 'Two-tabs-93Kx-7q', $$ = (s) => Array.from(document.querySelectorAll(s)), sleep = U.sleep;
  if (who === 'make') { await U.signUp({ email: mail, password: pw }); await U.click(/Explore with a sample/, { ms: 40000 }); await U.wait(() => $$('.bd-u-head a[href]').length >= 2, 'the sample', 90000); return { ok: true }; }
  await U.signIn(mail, pw);
  const open = async () => { await U.page('#tenants/requests'); (await U.wait(() => $$('.gl-task')[0], 'a request')).click(); await U.wait(() => U.find('Note'), 'the job', 60000); };
  await open(); await U.click('Note'); await sleep(600);
  const box = $$('.modal textarea, .anvil-modal textarea, .modal input, .anvil-modal input').filter((x) => x.offsetParent && !/date|file|checkbox/.test(x.type))[0];
  box.value = 'from tab ' + who; box.dispatchEvent(new Event('input', { bubbles: true })); box.dispatchEvent(new Event('change', { bubbles: true }));
  const early = window.AT - Date.now(); if (early < 0) throw new Error('not ready in time: ' + early);
  await sleep(early); await U.click('Add', { after: 0 }); const late = Date.now() - window.AT;
  await sleep(20000); await U.click('Close'); await sleep(800); await U.page('#home'); await open(); await sleep(1500);
  const notes = (U.dialog().match(/from tab (one|two)/g) || []).sort();
  return { ok: notes.join() === 'from tab one,from tab two', late: late, notes: notes };
})();

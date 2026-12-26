/* Two browsers, one account, one repair job, saving in the same second: both notes must be kept (Planner.change is one step). Run it in two
   drive.mjs processes a few seconds apart, window.WHO = 'one' | 'two' set before; 'one' makes the account. Needs new-dawn/kit/ui_helpers.js. */
(async function () {
  const U = window.UIH, who = window.WHO, mail = window.MAIL, pw = 'Two-tabs-93Kx-7q', $$ = (s) => Array.from(document.querySelectorAll(s)), sleep = U.sleep;
  if (who === 'one') { await U.signUp({ email: mail, password: pw }); await U.click(/Explore with a sample/, { ms: 20000 }); await U.wait(() => $$('.bd-u-head a[href]').length >= 2, 'the sample', 60000); }
  else { await sleep(45000); await U.signIn(mail, pw); }
  await U.page('#tenants/requests'); (await U.wait(() => $$('.gl-task')[0], 'a request')).click();
  await U.click('Note', { ms: 20000 }); await sleep(600);
  const box = $$('.modal textarea, .anvil-modal textarea, .modal input, .anvil-modal input').filter((x) => x.offsetParent && !/date|file|checkbox/.test(x.type))[0];
  box.value = 'from tab ' + who; box.dispatchEvent(new Event('input', { bubbles: true })); box.dispatchEvent(new Event('change', { bubbles: true }));
  await U.wait(() => Date.now() >= window.AT, 'the agreed second', 200000); const late = Date.now() - window.AT;
  await U.click('Add', { after: 0 }); await sleep(12000);
  window.UI_READY = false; location.reload(); return { late: late };
})();

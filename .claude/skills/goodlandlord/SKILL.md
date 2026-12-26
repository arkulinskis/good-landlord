---
name: goodlandlord
description: Context, workflow and recipes for Good Landlord (folder good-landlord-forms), the user's Anvil app built as native Anvil Forms (Python + HTML templates, a layout, custom components, RepeatingPanels). Landlord numbers (rent, claimable expenses, mortgage, cash flow, deal check) + tenant links to a permanent, hash-sealed record of messages and repair requests. Load this before any feature request, bug fix, restyle, content change or deploy for this app.
---

# Good Landlord: working on the app

**Read `APP_MAP.md` first**: it lists this app's pages, components, dialogs, server functions, tables and who
calls what, so changes don't need a re-read of the code. Regenerate it after every change
(`python -I APP_MAKER\standard\app_map.py goodlandlord`) and commit it with the change.

**What it is:** Good Landlord, for small landlords and their tenants. Landlords sign in and track properties,
mortgages, a ledger with tax-claimable categories, the rent roll, cash flow, equity and a "deal check" (profit if sold
today / in N years with appreciation sliders). Each tenancy has a private link (`#t/<token>`, no account) to a
permanent, tamper-evident record: messages and repair requests with every date (asked, seen, scheduled, started, done,
confirmed) sealed in a SHA-256 hash chain.

**Where it lives:**
- Folder `C:\Users\arkvi\Documents\CLAUDE\good-landlord-forms\` = the git clone of **github.com/arkulinskis/good-landlord**, branch `master`.
  "git" layout: the folder *is* the Anvil app. Anvil pulls master; pushing is the deploy. Live: **https://goodlandlord.arvioffice.com**.
- Converted to native Anvil Forms on branch `forms` from the JavaScript-template version, merged to master
  2026-11-07. The old folder `good-landlord` (source layout + tools/deploy.py) is retired: its deploy.py refuses
  to run. Its old guide (`good-landlord\.claude\skills\goodlandlord\SKILL.md`) still holds product recipes and content notes from the JavaScript
  version: read it for product knowledge only, never for file paths or workflow.
- Patterns from `C:\Users\arkvi\Documents\CLAUDE\APP_MAKER\template-forms` (the sections below are the template's; this app's own
  pages and modules are in APP_MAP.md). Anvil's own agent skills describe the same model: `client-forms`,
  `data-models`, `server-code`, `client-modules`, `anvil-yaml` (APP_MAKER/ANVIL_NOTES.md, "Native Anvil Forms").
- **README.md** lists every feature. Keep it up to date.

**What the user wants:** "a theme inspired by a warm home": linen background `#fbf4ea`, walnut ink `#2d2018`,
terracotta brand `#b4502a`, honey accent `#e19a35`, sage; dark mode = evening by the fireplace (`#1c1510`, brand
`#ef8a5c`). Fonts: Fraunces (headings, soft) + Nunito Sans (body). Radius 18px, warm brown-tinted shadows. Illustrations:
SVG houses (`GL.house`) whose windows glow with cash flow, door colour per property, chimney smoke, dusk-sky street.
Charts use two validated series colours `--gl-s1` (blue: value/income/principal) and `--gl-s2` (terracotta:
debt/expenses/interest), checked with the dataviz validator for colour-blind safety in both modes. The user asked for:
expenses you can claim, rent coming in, a mortgage calculator, appreciation percentage + bought price + sell-today value
to show if it's a good deal, cash flow and long-term profit; tenant link where all communication is recorded and nothing
can be deleted; basic PM tools (request a task, progress it, record when asked and when done). Claude assumes details and builds; Claude deploys. Mobile-first: every page must fit 390px.

## Workflow for any change

1. `git pull --ff-only` (Anvil commits "Edited ..." when the user changes something in the IDE; read those commits).
2. Edit: a page's template and Python side by side (`client_code/Pages/X/form_template.html` + `__init__.py`).
3. `python tools/check.py` (no -I) -> **ALL CHECKS PASSED**: Anvil's validator (`anvil validate`, type-checks every
   template and Python file against Anvil's API), JS syntax, asset hashes (`tools/assets.py`), server tests.
   Needs the Anvil CLI once: `npm install -g @anvil-works/anvil-cli`.
4. `python -I tools/ui_test.py` (Docker Desktop running) -> **ALL UI TESTS PASSED**: the folder runs as-is in the
   open-source Anvil App Server (container `goodlandlord-dev`) and headless Chrome walks tools/ui/flow.js, phone.js
   (true 390 px, no sideways scroll), admin.js and a11y.js (axe-core WCAG 2.2 AA on every page, light + dark, plus
   keyboard checks). Client edits show on reload; server edits need `--restart`. `--only a11y.js` runs one script.
   `--shots DIR` = screenshots of every page, desktop + phone, light + dark, guest + member: Read them.
5. Commit only your files as arkulinskis with the Co-Authored-By line; `git push origin master`.
   New tables/columns: tell the user to accept the **Schema Mismatch** alert ("The schema of the source code is correct").

## Architecture

```
anvil.yaml                 startup: module `startup`; db_schema; services; head_html (fonts, Prepsto, theme assets with ?v=)
client_code/
  startup.py               get_me, Privacy & Terms kit, router.start()
  router.py                PAGES (who may open each page), NAV (main menu), _form (page -> Form), go/href/replace
  state.py                 me(), call() (expected {"ok": False} -> toast + None), toast(), store, set_attr, dates
  auth.py                  sign in / up / reset / Continue with Google / sign out
  legal.py                 Privacy & Terms (installed from APP_MAKER/legal-kit; don't edit here)
  Layouts/Shell            header + account menu + footer + phone tab bar; slot "content"; refresh(page)
  Pages/                   Landing, Auth, Home (EXAMPLE), Profile, Admin (overview, feedback, users, demo data)
  Components/              custom components (Initials = the example); wrap any JS engine here
  Items/                   RepeatingPanel item templates: NavLink, ItemCard (EXAMPLE), FeedbackRow, UserRow
  Dialogs/                 dialog Forms for alert(): AddItem (EXAMPLE)
server_code/               common.py (C.*), Accounts, Admin, DemoData, Feedback, ExampleItems (EXAMPLE), SchemaCheck
theme/assets/              app.css (tokens + pages + the role layer), icons.css (generated), app-kit.js, theme.css
                           (loading spinner), icon.svg + PNGs (tools/make_icons.py)
tools/                     check.py, assets.py, build_icons.py, make_icons.py, ui_test.py + ui/, live/drive.mjs, testing/
```

## How things are done here

- **Page** = `client_code/Pages/X/` with `<anvil-form layout="Good_Landlord.Layouts.Shell"><anvil-block slot="content">`
  and `class X(XTemplate)` taking `args=()` (the URL parts after `#x/`). Register it in router.py: `PAGES`, `_form`,
  and `NAV` if it belongs in the menu (max 4). Add its address to tools/ui/phone.js and its journey to flow.js.
- **The layout is reused between pages** (open_form keeps the Shell when the layout matches): anything in the Shell
  that depends on the user or the page goes in `Shell.refresh(page)`.
- **Navigation** = plain `<a href="#page">`; in code `router.go("page", arg)`; build links with `router.href`.
- **Static copy** = plain HTML in the template. **Text that changes** = a `Label` (role for the look).
- **Actions** = Anvil `Button` + `@handle("name", "click")`, roles `["btn", "btn-primary", "ic-plus"]`. Button roles
  are aliases of `.ui-btn` in app.css: `btn-primary`, `btn-ghost`, `btn-danger` + `btn-solid`, `btn-sm`, `btn-lg`,
  `btn-icon`, `btn-block`. Icons: role `ic-<name>` on Buttons/Links, `<i class="ic ic-<name>">` in HTML
  (names in app-kit.js `UI.ICONS`; add one there and run tools/build_icons.py).
- **Inputs** = TextBox / TextArea / DropDown / CheckBox (styled by app.css through `.ui input`, `.ui textarea`).
  Read `.text` / `.selected_value` / `.checked`; `pressed_enter` for Enter.
- **Plain HTML that changes** = `anvil:name="x"`, then `self.x.visible`, `self.x.classes["on"] = ...`,
  `self.x.style[...]`; attributes with `state.set_attr(self.x, "href", ...)`. Native clicks:
  `anvil:on-dom:click="self.x_click"` + `def x_click(self, event)`.
- **Lists** = `RepeatingPanel` + an `Items/` Form; never build repeated HTML strings. Bind fields in the item template
  (`bind:text="self.item['title']"`). Grid/flex CSS goes on the panel's items container: `.anvil-role-<role> > div`.
  Item -> page: `self.parent.raise_event("x-something", ...)` + `panel.add_event_handler("x-something", ...)`.
  Role `contents` lets a panel's items join the surrounding grid.
- **Dialogs** = a Form in `Dialogs/`, `alert(Form(...), buttons=[], role="app-dialog")`; it closes itself with
  `self.raise_event("x-close-alert", value=...)`. Yes/no: `confirm(text, title=..., buttons=[("Cancel", False), ("Delete", True)])`.
- **Toasts** = `state.toast(msg, "ok" | "error")` (Anvil Notification with roles).
- **Server calls** = `state.call("fn", ...)` for normal flows (expected `{"ok": False, "error"}` -> toast, returns None);
  a page that shows a friendly state instead (not found, private) calls `anvil.server.call` and checks `ok` itself.
  Server functions: `@anvil.server.callable(require_user=True)`, `C.require_user()` / `C.require_admin()`, ownership
  checks, return plain dicts (`C.ok(...)` / `C.fail("...")`), never other people's emails. Tables are `client: none`.
- **JavaScript** only for engines Python is too slow for (canvas, SVG drawing, WebGL, audio, maps, PDF): put it in
  `theme/assets/<name>.js`, load it in head_html (then `python tools/assets.py`), wrap it in one Python module
  (`from anvil.js import window`) and/or a `Components/` custom component. Little Hero Books is the worked example.

- **Accessibility (WCAG 2.2 AA, the legal bar; 2026-11-04)**: tools/ui/a11y.js runs axe-core on every page (light +
  dark, guest + member) and fails on serious problems; add new pages to its PUBLIC/MEMBER lists. The rules:
  - Text colours reach 4.5:1 on every surface: check new tokens (`--c-faint`, `--c-accent` used as text, status
    colours on their `-soft` fills). Text on good/bad/warn fills is `var(--c-on-status)` (white light, ink dark).
  - Every field has a name: wrap it in `<label class="ui-field"><span>Caption</span>...</label>`, or
    `state.set_control_attr(box, "aria-label", "...")` when the caption isn't a label (set it AFTER `.items` on a
    DropDown: Anvil rebuilds the select). Name/email/phone/password get `autocomplete` (set_control_attr).
  - The page's title Label is a heading: `state.heading(label, 1)` (one per page; Labels render as divs).
  - Toggle buttons say they're on: `.ui-seg` buttons get aria-pressed from the "on" class automatically (app-kit.js);
    elsewhere `state.set_control_attr(btn, "aria-pressed", ...)`. Never `role="tablist"` without real tabs.
  - Messages that appear are read out: roles msg-error/msg-note get role alert/status automatically; other changing
    Labels: `state.live(label)`. Hidden text just for screen readers: Label role `sr`.
  - When a click redraws a RepeatingPanel, keep the keyboard's place: give the item's button a `data-key` and call
    `state.refocus(panel, key)` after the event (PlanPlate's Items/Chip). Buttons have no `.focus()`: `state.focus(btn)`.
  - Images: content images get real alt text (photos: their caption); decorative ones `alt=""`; a Button icon image
    is set to alt="" automatically. Hidden anti-spam fields: `tabindex=-1`, `autocomplete=off`.

- **Design kit (2026-11-05)**: `APP_MAKER/design/README.md` is the bar for every visual change (craft floor, the
  "AI-made" tells, motion rules, worst-case data). app.css carries its CSS between `design-kit:start/end` (easing and
  duration tokens, browser surfaces, text wrapping, press feedback, gentle reduced motion): every transition uses
  `--ease-*` / `--dur-*`, no `ease-in`, no `transition: all`, no eyebrow labels, no gradient text. Checks:
  `python -I APP_MAKER/tools/design_check.py goodlandlord` (source; check.py prints its summary) and tools/ui/design.js
  (rendered, desktop + phone, inside ui_test.py; add new pages to its PUBLIC/MEMBER). Deliberate exceptions:
  `design-ok: <rule>` comment on the line.

## Recipes

- **New table or column:** `db_schema` in anvil.yaml (same shape as the existing tables, `client: none`), then add it
  to server tests. Deploy, then the Schema Mismatch step. Personal data -> the legal kit (below).
- **New server function:** in a server module + tests in tools/testing/test_server.py (happy path, bad input,
  someone not allowed; public ones in `PUBLIC`).
- **Demo content:** DemoData.py (`is_demo=True`, `DEMO_TABLES`, children first).
- **Restyle:** tokens at the top of app.css (light and dark blocks), fonts in head_html, the spinner in theme.css
  (`python -I APP_MAKER/tools/loaders.py apply goodlandlord <preset>`), `LEGAL_THEME` in startup.py.
- **Icon:** edit theme/assets/icon.svg, `python -I tools/make_icons.py`, then `python tools/assets.py`.

## Repair photos (Cloudflare R2, 2026-11-18)

- Server `Photos.py` (read its docstring), table `photos` (pending -> attached), client `theme/assets/gl-photos.js`
  (pick + shrink + PUT), `Components/PhotoPicker`, `Items/PhotoThumb`; used by Dialogs/NewTask (`tickets=` arg) and
  Dialogs/TaskView (Add photos), shown in Items/ThreadEntry and counted on Items/TaskCard.
- Worker `tools/cloudflare/worker.js` (private: GET/META/PUT/DELETE all need an HMAC-signed link; PUT refuses to
  overwrite and stores the SHA-256). Deploy/test: `python -I tools/cloudflare/deploy.py [--test]`; the App Secret value
  lives in `~/.goodlandlord/cloudflare_photos.txt` (never commit it). Live: https://goodlandlord-photos.addanapp.workers.dev
- The seal: `Record.append(..., photos=rows)` adds `|photos:<sorted sha256s>` to the digest and marks the rows attached;
  entries without photos hash exactly as before. Never add a callable that removes an attached photo.
- Tests: server tests fake the Worker (`anvil.http.REPLIES`); `python -I tools/ui_test.py --only photos.js` runs the
  whole flow through the REAL Worker (ui_test.py passes the secret to the App Server). Test files come from
  `GLPhotos.testFiles`, not the system picker.

## Condition reports, renewal offers, free calculator (2026-11-20)

- `server_code/Agreements.py` (read its docstring): reports, answers, offers and acceptances are Record entries with an
  `event` (`report_move_in/out`, `report_agreed/disputed`, `renewal_offer/accepted/talk/applied`) and a fixed body shape
  (room lines `Room: Condition — note`, offers end with a `Terms: rent .. · was .. · from .. · until ..` line).
  `Agreements.summary(entries)` reads them back; it rides on `get_tenancy` / `tenant_view` as `agreements`, and
  `tenancy_dict` carries `renewal` (Home's attention rows). Never change the body shapes: old entries must still parse.
- Client: Dialogs/ConditionReport (+ Items/RoomRow), Dialogs/ReportView (+ Items/RoomLine), Dialogs/RenewalPlan,
  Items/ReportRow; cards on Pages/Tenancy and Pages/TenantPage; `gl.add_days` / `gl.add_months` (dates via gl.js).
- `#calculator` = Pages/Calculator, public, no server call (GL.calcVM / drawCalc); browser key `goodlandlord.calc.public`.
  `state.store_get` returns a JavaScript object: read it with `.get(key)`, never `.items()`.

## The building, the books, the pack (New Dawn, 2026-12-25)
- `Components/Building` + `theme/assets/gl-nd.js` (`GLScene.mount/still`) take `gl.building(p, month)` dicts; `gl.rent_state(t, month)`
  is the ONE place that says paid / part / late / due / soon / none. Rent rows, Home and the pack all use it.
- `server_code/Books.py`: receipts, regular costs, import, rules, `pack_files`. New tables `receipts`, `regular_costs`, `import_rules`;
  `Books.ready()` is False until the schema is accepted, and the panels say so.
- `client_code/statement.py` is pure Python (run it outside Anvil to try a new bank format). Lines are never dropped silently:
  every one lands in a group. `settle_regular` needs the exact due date, so nothing is written twice.
- Paid: `Portfolio.room_for_one_more` (second unit, was_free) and `Books.pack_files`. CSV, print, import and receipts stay free.
- Screenshots of member pages: `tools/ui/seed.js` signs up and loads the sample.

## Round 2: Québec, reminders, jobs, accountant (New Dawn, 2026-12-26)
- **Every January:** add the Tribunal's new percentage as a line in `RATES` in `client_code/tal.py`, and set `CHECKED`. Until then the page says it isn't out.
- `tal.py` (law, dates, notice), `nudge.py`, `splitter.py`, `whatif.py`, `receipt_read.py`, `statement.py` are pure Python with tests in
  `tools/testing/test_client.py`. Two examples there match the Tribunal's own tool to the dollar.
- `server_code/Planner.py`: table `workings` (one row per kind + ref: increase, nudge, job, split, rule, whatif, payer) and `key_dates`. Change a working only
  through `Planner.change`, which reads and saves in one step. `server_code/Accountant.py`: `accountant_links`; what a link shows is cut down on the server.
- One step = `@C.in_one_step`, never `@tables.in_transaction`: Anvil refuses a transaction inside another ("You already have a transaction open here").
- Québec has no security deposits: the deposit field and wording hide when `gl.region() == "qc"`.
- Browser tests: `tools/ui/round2.js` (all ten ideas; load new-dawn/kit/ui_helpers.js first), `tools/ui/receipts.js` + `tools/testing/receipt_rate.py` (reading rates).

## Gotchas

- The local App Server (1.18) lags hosted Anvil: no `HtmlComponent.attrs` (use state.set_attr), `Notification(role=)`
  raises (state.toast falls back), notifications are `.anvil-alert[data-notify]`, components are wrapped in
  `<anvil-dropzone>` (app.css: `display: contents`). app.css styles both. Test on hosted Anvil too for big changes.
- Anvil's alert() without `large=True` is a 300 px modal: our role `app-dialog` widens it.
- Headless Chrome: Anvil's service worker breaks reused profiles (drive.mjs bypasses it); phone width needs device
  emulation (`MOBILE=390,844`), windows can't go below ~500 px.
- `require_secure_passwords` rejects leaked passwords: tests use random ones.
- Heredocs in the Bash tool mangle quotes: write files with the Write tool.
- A script's `el.focus()` doesn't always match `:focus-visible`, so tests check focus rings through the CSS rules,
  not computed styles. Never put `outline: none` on `input:focus` without `:not([type=checkbox]):not([type=radio])`.
- Never write Anvil's theme-colour token pattern (percent, `color:`, name, percent) in theme.css.

## Privacy & Terms (legal kit)

From `C:/Users/arkvi/Documents/CLAUDE/APP_MAKER/legal-kit`: change `apps/goodlandlord.json`, then there
`python -I build.py goodlandlord && python -I install.py goodlandlord` (writes theme/assets/legal-kit.js,
client_code/legal.py, server_code/legal_server.py and the head_html tag), then `python tools/assets.py` and deploy.
Sign-up keeps the tick box (`legal.consent_field()` in Pages/Auth). Feedback = Prepsto only ("Submit feedback").
- Client and server modules share ONE Python package: a server module can't have the same name as a client
  package or module (server `Items.py` + client `Items/` = "Cannot resolve imported module"). The template's example
  server module is `ExampleItems.py` for that reason.

## Leases view (New Dawn, 2026-12-25)
- `gl.lease_state(tenancy)` gives act / plan / wait / set / open with its text and offer-by date (`NOTICE_DAYS` = 60); `gl.lease_building(p)`
  turns a property into scene units (`lease_*` states in `theme/assets/gl-nd.js`). All client side: no table or server call of its own.
- `Components/LeasesPanel` + `Items/LeaseRow` = `#tenants/leases`; Home's switch shows the same through `Building.show(...)`.
  Open the offer dialog with `RenewalPlan.plan(tenancy, pct)`; it returns after the offer is sealed in the record.
- Browser Python writes `"%g" % -2` as `-02`: format the absolute value and add the sign yourself.

/* gl-nd.js: the cutaway buildings (Components/Building). One model per property with its front wall taken off, so every
   rental unit shows what the landlord needs to know today, from their own data:
     lamps on, warm       this month's rent is in          (badge: tick)
     lamps half up        part of it is in                 (badge: half disc)
     dark, small red lamp the rent is late                 (badge: !)
     daylight             due later this month             (badge: clock)
     bare floor, boxes    nobody lives there               (badge: key)
     ladder + wrench      an open repair request
   GLScene.mount(el, data, onPick) -> {update(data), dispose()}   data = {buildings: [gl.building()], selected: unit id}
   GLScene.still(data) -> an SVG of the same thing: what people see before three.js loads, and without WebGL.
   Drawing goes through ND.stage (nd-stage.js). Everything here is also a list of real buttons next to the scene. */
(function () {
  'use strict';
  var W = 1.9, H = 1.36, D = 1.75, T = .09;
  var DOORS = { red: '#b4502a', honey: '#d98f2b', sage: '#6f8f58', blue: '#3f6f98', plum: '#7d4a6a', walnut: '#6b4a33' };
  var SKIN = { house: ['#ead9bd', '#5b4032'], cottage: ['#c9d2b8', '#6a4030'], duplex: ['#b9694a', '#4b3a34'], triplex: ['#a95f45', '#4b3a34'],
    townhouse: ['#93a5b1', '#454a55'], condo: ['#d9d3c8', '#5b5a5c'], apartment: ['#c98d62', '#564a44'], other: ['#ead9bd', '#5b4032'] };
  var PAPER = ['#f3dcb8', '#cfdcc2', '#d3dee6', '#f2cfbf', '#e6d6ea', '#f0e3a9'];
  var TINT = { paid: [1.32, 1.12, .84], part: [.98, .86, .72], due: [.92, .88, .82], soon: [.95, .95, .95], late: [.4, .38, .47], vacant: [.86, .89, .94], none: [.9, .9, .9] };
  var GLOW = { paid: 1, part: .5, due: .22, soon: 0, late: 0, vacant: 0, none: 0 };
  var BULB = { paid: '#fff0c4', part: '#ffd98f', due: '#e9cf9a', soon: '#d8cdbb', late: '#e2412f', vacant: '#cfcac2', none: '#d8cdbb' };
  var MARK = { paid: ['#3f7a2c', 'tick'], part: ['#b06a00', 'half'], due: ['#b06a00', 'clock'], soon: ['#7a6552', 'clock'], late: ['#b3372b', 'bang'],
    vacant: ['#4f6b84', 'key'], none: ['#7a6552', 'clock'] };

  /* lease mode (gl.lease_building): lit = settled, half = to plan or waiting, dark = needs you now, daylight = month to month */
  [['lease_set', 'paid'], ['lease_plan', 'part', ['#b06a00', 'clock']], ['lease_wait', 'due', ['#3f6f98', 'half']], ['lease_act', 'late'], ['lease_open', 'soon']].forEach(function (a) {
    TINT[a[0]] = TINT[a[1]]; GLOW[a[0]] = GLOW[a[1]]; BULB[a[0]] = BULB[a[1]]; MARK[a[0]] = a[2] || MARK[a[1]];
  });

  /* Which cells (column, floor) each unit takes, by kind of building. */
  function plan(b) {
    var n = Math.max(1, b.rooms.length), k = b.kind, u = [], i, cols = 2, floors = n, flat = false, closed = [];
    if (n === 1 && (k === 'house' || k === 'other')) { u = [[[0, 0, 'living'], [1, 0, 'kitchen'], [0, 1, 'bed'], [1, 1, 'bath']]]; floors = 2; }
    else if (n === 1 && k === 'townhouse') { cols = 1; floors = 3; u = [[[0, 0, 'kitchen'], [0, 1, 'living'], [0, 2, 'bed']]]; }
    else if (n === 1 && (k === 'condo' || k === 'apartment')) {
      floors = 4; flat = true; u = [[[0, 2, 'living'], [1, 2, 'bed']]];
      [0, 1, 3].forEach(function (f) { closed.push([0, f], [1, f]); });
    } else if (k === 'apartment' || k === 'condo' || n > 4) {
      cols = n > 9 ? 4 : n > 4 ? 3 : 2; floors = Math.ceil(n / cols); flat = true;
      for (i = 0; i < n; i++) u.push([[i % cols, Math.floor(i / cols), i % 2 ? 'bed' : 'living']]);
      for (i = n; i < cols * floors; i++) closed.push([i % cols, Math.floor(i / cols)]);
    } else { for (i = 0; i < n; i++) u.push([[0, n - 1 - i, 'living'], [1, n - 1 - i, i % 2 ? 'bed' : 'kitchen']]); flat = k === 'triplex'; }
    return { units: u, cols: cols, floors: floors, flat: flat, closed: closed, w: cols * W + T * 2, h: floors * H + T };
  }
  function layout(data) {
    var x = 0, out = [], top = 0;
    data.buildings.forEach(function (b) {
      var p = plan(b); p.b = b; p.x = x + p.w / 2; x += p.w + 1.25;
      p.top = p.h + (p.flat ? .35 : 1.15); top = Math.max(top, p.top); out.push(p);
    });
    var w = Math.max(1, x - 1.25);
    out.forEach(function (p) { p.x -= w / 2; });
    return { list: out, w: w, top: top };
  }

  /* ---------------------------------------------------------------- small modelling kit: parts -> one coloured mesh */
  function Kit(T3) {
    var parts = [], col = new T3.Color(), m = new T3.Matrix4(), q = new T3.Quaternion(), e = new T3.Euler(), one = new T3.Vector3(1, 1, 1);
    function add(g, color, x, y, z, rx, ry, rz) {
      g = g.index ? g.toNonIndexed() : g;
      m.compose(new T3.Vector3(x, y, z), q.setFromEuler(e.set(rx || 0, ry || 0, rz || 0)), one); g.applyMatrix4(m);
      parts.push([g, col.set(color).clone()]); return api;
    }
    /* a box with softly rounded edges (a 3x3x3 box whose outer ring is pulled onto the radius) */
    function rbox(w, h, d, r) {
      var g = new T3.BoxGeometry(1, 1, 1, 3, 3, 3), p = g.attributes.position, nn = g.attributes.normal, s = [w / 2, h / 2, d / 2], v = [0, 0, 0], i, k, l;
      r = Math.min(r == null ? .035 : r, w / 2, h / 2, d / 2);
      for (i = 0; i < p.count; i++) {
        v[0] = p.getX(i); v[1] = p.getY(i); v[2] = p.getZ(i); var c = [], n = [];
        for (k = 0; k < 3; k++) { c[k] = Math.sign(v[k]) * (s[k] - r); n[k] = Math.abs(v[k]) > .4 ? Math.sign(v[k]) : 0; }
        l = Math.hypot(n[0], n[1], n[2]) || 1;
        p.setXYZ(i, c[0] + n[0] / l * r, c[1] + n[1] / l * r, c[2] + n[2] / l * r); nn.setXYZ(i, n[0] / l, n[1] / l, n[2] / l);
      }
      return g;
    }
    var api = {
      box: function (c, w, h, d, x, y, z, r, rx, ry, rz) { return add(rbox(w, h, d, r), c, x, y, z, rx, ry, rz); },
      cyl: function (c, r1, r2, h, x, y, z, rx, ry, rz) { return add(new T3.CylinderGeometry(r1, r2, h, 16), c, x, y, z, rx, ry, rz); },
      ball: function (c, r, x, y, z, sy) { var g = new T3.SphereGeometry(r, 14, 10); g.scale(1, sy || 1, 1); return add(g, c, x, y, z); },
      tri: function (c, w, h, d, x, y, z) {
        var s = new T3.Shape(); s.moveTo(-w / 2, 0); s.lineTo(w / 2, 0); s.lineTo(0, h); s.closePath();
        return add(new T3.ExtrudeGeometry(s, { depth: d, bevelEnabled: false }), c, x, y, z, 0, Math.PI / 2, 0);
      },
      plane: function (c, w, h, x, y, z) { return add(new T3.PlaneGeometry(w, h), c, x, y, z); },
      build: function (uv) {
        var n = 0; parts.forEach(function (p) { n += p[0].attributes.position.count; });
        var P = new Float32Array(n * 3), N = new Float32Array(n * 3), C = new Float32Array(n * 3), U = uv ? new Float32Array(n * 2) : null, o = 0;
        parts.forEach(function (p) {
          var g = p[0], c = g.attributes.position.count, i;
          P.set(g.attributes.position.array, o * 3); N.set(g.attributes.normal.array, o * 3); if (U) U.set(g.attributes.uv.array, o * 2);
          for (i = 0; i < c; i++) { C[(o + i) * 3] = p[1].r; C[(o + i) * 3 + 1] = p[1].g; C[(o + i) * 3 + 2] = p[1].b; }
          o += c; g.dispose();
        });
        var out = new T3.BufferGeometry();
        out.setAttribute('position', new T3.BufferAttribute(P, 3)); out.setAttribute('normal', new T3.BufferAttribute(N, 3)); out.setAttribute('color', new T3.BufferAttribute(C, 3));
        if (U) out.setAttribute('uv', new T3.BufferAttribute(U, 2));
        parts = []; return out;
      }
    };
    return api;
  }

  /* ---------------------------------------------------------------- furniture (x, y = the cell's floor centre, z = 0 mid depth) */
  var WOOD = '#a8733f', DARK = '#5a3d29', CREAM = '#f6ecdc';
  function furnish(k, kind, x, y, seed, door) {
    var bz = -D / 2 + T, a = [door, '#6f8f58', '#c9813a', '#5f8199'][seed % 4];
    if (kind === 'living') {
      k.box('#e8d3b4', 1.15, .02, .8, x, y + .01, .15, .01);
      k.box(a, .95, .17, .42, x - .15, y + .16, bz + .38, .06).box(a, .95, .36, .13, x - .15, y + .32, bz + .19, .06);
      k.box(a, .13, .27, .42, x - .62, y + .2, bz + .38, .05).box(a, .13, .27, .42, x + .32, y + .2, bz + .38, .05);
      k.box(CREAM, .2, .18, .08, x - .4, y + .34, bz + .32, .04, -.25, .2, 0);
      k.cyl(WOOD, .22, .22, .035, x + .05, y + .2, .24).cyl(DARK, .03, .05, .19, x + .05, y + .1, .24).cyl('#7fa0a8', .035, .03, .07, x + .1, y + .25, .22);
      k.cyl('#b86a48', .08, .06, .14, x + .68, y + .07, bz + .28).ball('#5f7f4a', .15, x + .68, y + .32, bz + .28, 1.35).ball('#7a9a5e', .1, x + .76, y + .24, bz + .34, 1.2);
      k.box(DARK, .36, .28, .03, x - .3, y + .82, bz + .02, .008).box('#e9b765', .29, .21, .03, x - .3, y + .82, bz + .03, .005);
    } else if (kind === 'kitchen') {
      k.box(CREAM, 1.0, .4, .32, x - .32, y + .2, bz + .18, .02).box(DARK, 1.04, .04, .36, x - .32, y + .42, bz + .19, .012);
      k.box('#cbd4d6', .36, .88, .34, x + .5, y + .44, bz + .19, .04).box('#8b979b', .02, .2, .03, x + .37, y + .55, bz + .37, .005);
      k.box(CREAM, .84, .24, .2, x - .4, y + .95, bz + .12, .02);
      k.cyl('#b4502a', .06, .055, .09, x - .1, y + .48, bz + .2).cyl('#c9ccd0', .015, .015, .13, x - .46, y + .5, bz + .1);
      k.cyl(WOOD, .27, .27, .035, x + .12, y + .36, .3).cyl(DARK, .03, .1, .34, x + .12, y + .17, .3);
      [-.34, .58].forEach(function (dx) { k.box(DARK, .19, .03, .19, x + dx, y + .22, .3, .01).box(DARK, .03, .26, .19, x + dx + (dx < 0 ? -.08 : .08), y + .35, .3, .01).cyl(DARK, .07, .08, .2, x + dx, y + .1, .3); });
    } else if (kind === 'bed') {
      k.box(WOOD, .92, .14, 1.05, x - .25, y + .12, bz + .58, .03).box(WOOD, .96, .5, .07, x - .25, y + .3, bz + .05, .03);
      k.box('#fbf6ec', .86, .13, 1.0, x - .25, y + .25, bz + .58, .05).box(a, .89, .09, .62, x - .25, y + .31, bz + .78, .04);
      k.box('#fffdf8', .32, .09, .2, x - .45, y + .35, bz + .24, .04).box('#fffdf8', .32, .09, .2, x - .06, y + .35, bz + .24, .04);
      k.box(WOOD, .24, .26, .24, x + .42, y + .13, bz + .18, .02).cyl(CREAM, .05, .08, .1, x + .42, y + .39, bz + .18).cyl(DARK, .012, .012, .1, x + .42, y + .31, bz + .18);
      k.box(DARK, .28, .8, .3, x + .73, y + .4, bz + .2, .02);
    } else {
      k.box('#fffdf8', .95, .3, .42, x - .25, y + .16, bz + .28, .1).box('#a9cbd6', .8, .02, .29, x - .25, y + .305, bz + .28, .008);
      k.cyl('#c9ccd0', .015, .015, .2, x + .14, y + .4, bz + .16).box('#fffdf8', .26, .12, .24, x + .5, y + .45, bz + .16, .05).cyl('#fffdf8', .04, .06, .4, x + .5, y + .2, bz + .16);
      k.box('#cfe0e6', .26, .34, .02, x + .5, y + .84, bz + .02, .01).box('#d6c3a3', .5, .02, .32, x + .1, y + .01, .3, .01);
    }
  }
  function ladder(k, x, y, urgent) {
    var c = '#e0a23a', z = .52;
    [-.13, .13].forEach(function (dx) { k.box(c, .03, .74, .035, x + dx, y + .36, z, .008, .22).box('#b9822b', .03, .72, .03, x + dx, y + .35, z - .28, .008, -.2); });
    for (var i = 0; i < 4; i++) k.box(c, .28, .025, .07, x, y + .14 + i * .16, z + .06 - i * .036, .008);
    k.box(urgent ? '#b3372b' : '#3f6f98', .3, .15, .17, x + .38, y + .08, z + .05, .03).box(DARK, .14, .03, .03, x + .38, y + .19, z + .05, .01);
  }
  function tree(k, x, z, s, tone) {
    k.cyl('#6b4a33', .05 * s, .08 * s, .7 * s, x, .35 * s, z);
    var g = tone ? ['#7d9a58', '#8fac66', '#6d8a4b'] : ['#5f7f4a', '#6f9156', '#52703f'];
    k.ball(g[0], .42 * s, x, .98 * s, z, 1.05).ball(g[1], .3 * s, x + .25 * s, 1.18 * s, z + .1 * s).ball(g[2], .32 * s, x - .26 * s, .86 * s, z + .12 * s).ball(g[1], .24 * s, x - .08 * s, 1.38 * s, z);
  }

  function badge(T3, color, icon) {
    var c = document.createElement('canvas'); c.width = c.height = 128; var g = c.getContext('2d');
    g.beginPath(); g.arc(64, 64, 58, 0, 7); g.fillStyle = '#fffcf7'; g.fill();
    g.beginPath(); g.arc(64, 64, 49, 0, 7); g.fillStyle = color; g.fill();
    g.strokeStyle = g.fillStyle = '#fffcf7'; g.lineWidth = 11; g.lineCap = g.lineJoin = 'round'; g.beginPath();
    if (icon === 'tick') { g.moveTo(41, 66); g.lineTo(58, 83); g.lineTo(89, 47); g.stroke(); }
    else if (icon === 'bang') { g.moveTo(64, 36); g.lineTo(64, 70); g.stroke(); g.beginPath(); g.arc(64, 90, 7, 0, 7); g.fill(); }
    else if (icon === 'half') { g.arc(64, 64, 26, Math.PI / 2, Math.PI * 1.5); g.fill(); g.lineWidth = 6; g.beginPath(); g.arc(64, 64, 26, 0, 7); g.stroke(); }
    else if (icon === 'clock') { g.lineWidth = 8; g.arc(64, 64, 27, 0, 7); g.stroke(); g.beginPath(); g.moveTo(64, 48); g.lineTo(64, 65); g.lineTo(76, 72); g.stroke(); }
    else if (icon === 'key') { g.lineWidth = 9; g.arc(50, 64, 13, 0, 7); g.moveTo(63, 64); g.lineTo(92, 64); g.lineTo(92, 77); g.moveTo(79, 64); g.lineTo(79, 74); g.stroke(); }
    else { g.lineWidth = 13; g.moveTo(47, 82); g.lineTo(72, 57); g.stroke(); g.lineWidth = 10; g.beginPath(); g.arc(80, 49, 13, -.2, Math.PI * 1.35); g.stroke(); }
    var t = new T3.CanvasTexture(c); t.colorSpace = T3.SRGBColorSpace; t.anisotropy = 4;
    return new T3.SpriteMaterial({ map: t, depthTest: false, transparent: true });
  }

  /* ---------------------------------------------------------------- the scene */
  function build(data, onPick) {
    return function (ctx) {
      var T3 = ctx.THREE, scene = ctx.scene, L = layout(data), night = document.documentElement.classList.contains('ui-dark');
      var mats = {}, units = {}, puffs = [];
      function mark(name) { var m = name === 'wrench' ? ['#c26a10', 'wrench'] : name === 'urgent' ? ['#b3372b', 'wrench'] : MARK[name]; return mats[name] || (mats[name] = badge(T3, m[0], m[1])); }
      var R = ctx.renderer; R.shadowMap.enabled = true; R.shadowMap.type = T3.PCFSoftShadowMap; R.shadowMap.autoUpdate = false; R.shadowMap.needsUpdate = true;
      scene.add(new T3.HemisphereLight(night ? '#aebbd6' : '#fff6e6', night ? '#4a3a30' : '#c8a988', night ? 1.25 : 1.75));
      var sun = new T3.DirectionalLight(night ? '#cfd8f2' : '#ffe9c9', night ? 1.5 : 2.5), far = L.w / 2 + 2.5;
      sun.position.set(-L.w * .28 - 2.5, L.top + 4.2, 8.5); sun.target.position.set(0, L.top * .35, 0); sun.castShadow = true;
      sun.shadow.mapSize.set(ctx.small ? 1024 : 2048, ctx.small ? 1024 : 2048); sun.shadow.bias = -.0006; sun.shadow.normalBias = .025; sun.shadow.radius = 5;
      var sc = sun.shadow.camera; sc.left = -far; sc.right = far; sc.top = L.top + 1.5; sc.bottom = -L.top; sc.near = 1; sc.far = 32;
      var rim = new T3.DirectionalLight('#ffd0a0', night ? .5 : .8); rim.position.set(6, 4, -5); scene.add(sun, sun.target, rim);
      var solid = new T3.MeshStandardMaterial({ vertexColors: true, roughness: .86, metalness: 0 });
      function mesh(g, mat, cast, get) { var o = new T3.Mesh(g, mat); o.castShadow = !!cast; o.receiveShadow = !!get; scene.add(o); return o; }

      var gc = document.createElement('canvas'); gc.width = gc.height = 128; var g2 = gc.getContext('2d'), rg = g2.createRadialGradient(64, 40, 4, 64, 58, 64);
      rg.addColorStop(0, 'rgba(255,214,140,.95)'); rg.addColorStop(.45, 'rgba(255,190,105,.38)'); rg.addColorStop(1, 'rgba(255,180,90,0)'); g2.fillStyle = rg; g2.fillRect(0, 0, 128, 128);
      var glowTex = new T3.CanvasTexture(gc); glowTex.colorSpace = T3.SRGBColorSpace;

      var k = Kit(T3), gw = L.w + 2.6, gd = 4.6;
      /* the plot: a wooden base like an architect's model, grass, pavement */
      k.box(night ? '#4a3426' : '#8a6040', gw + .16, .16, gd + .16, 0, -.2, .35, .06).box(night ? '#4d6140' : '#93a96b', gw, .16, gd, 0, -.09, .35, .07);
      k.box(night ? '#7b7268' : '#d8cbb6', gw - .2, .03, .62, 0, .0, 2.18, .012);
      for (var s = -Math.floor(gw / 1.7); s <= gw / 1.7; s++) if (Math.abs(s * .85) < gw / 2 - .3) k.box(night ? '#6b635a' : '#c4b59d', .02, .032, .6, s * .85, .002, 2.18, .004);
      tree(k, -L.w / 2 - .72, -.55, 1.15, 0); tree(k, L.w / 2 + .72, -.2, .95, 1);
      L.list.forEach(function (p, i) {
        if (i) tree(k, p.x - p.w / 2 - .62, -.75, .9 + (i % 2) * .35, i % 2);
        k.box(night ? '#7b7268' : '#d8cbb6', .5, .03, .95, p.x - p.w / 2 + .42, .0, 1.42, .012);
        for (var q = 0; q < p.cols * 2; q++) k.ball(q % 2 ? '#6f9156' : '#5f7f4a', .13 + (q * 7 % 3) * .02, p.x - p.w / 2 + .95 + q * (p.w - 1.1) / Math.max(1, p.cols * 2 - 1), .1, D / 2 + .2, .85);
        var mx = p.x - p.w / 2 + .02; k.box(DARK, .05, .5, .05, mx, .25, 1.75, .01).box(DOORS[p.b.door] || DOORS.red, .17, .15, .28, mx, .56, 1.75, .05).box(CREAM, .02, .13, .03, mx + .1, .66, 1.82, .005);
      });
      mesh(k.build(), solid, true, true);

      L.list.forEach(function (p) {
        var b = p.b, skin = SKIN[b.kind] || SKIN.house, door = DOORS[b.door] || DOORS.red, x0 = p.x - p.w / 2, taken = {};
        /* shell: slabs, side and back walls, party walls */
        k.box('#c9b79c', p.w + .18, .1, D + .28, p.x, .02, .02, .02);
        for (var f = 0; f <= p.floors; f++) k.box(f && f < p.floors ? '#efe4d1' : skin[0], p.w + (f ? .06 : 0), T, D + .06, p.x, f * H + T / 2, 0, .015);
        k.box(skin[0], T, p.h, D, x0 + T / 2, p.h / 2, 0, .015).box(skin[0], T, p.h, D, x0 + p.w - T / 2, p.h / 2, 0, .015).box(skin[0], p.w, p.h, T, p.x, p.h / 2, -D / 2, .015);
        for (f = 0; f < p.floors; f++) for (var sx = 0; sx < 2; sx++) k.box(CREAM, .03, .5, .44, x0 + (sx ? p.w + .005 : -.005), f * H + .78, -.1, .01).box(night ? '#6d7f95' : '#a9c4d2', .035, .4, .34, x0 + (sx ? p.w + .008 : -.008), f * H + .78, -.1, .008);
        /* floors that aren't yours (a condo in a tower), or spare cells: a closed front with windows */
        p.closed.forEach(function (c) {
          var cx = x0 + T + (c[0] + .5) * W, cy = c[1] * H + T;
          k.box(skin[0], W + .02, H - .02, T, cx, cy + H / 2 - .04, D / 2 - .04, .012);
          [-.45, .45].forEach(function (dx) { k.box(CREAM, .5, .72, .05, cx + dx, cy + .66, D / 2, .015).box(night ? '#66778c' : '#9fbccb', .42, .64, .05, cx + dx, cy + .66, D / 2 + .012, .01).box(CREAM, .02, .64, .02, cx + dx, cy + .66, D / 2 + .04, .004); });
        });
        /* roof */
        if (p.flat) {
          k.box(skin[1], p.w + .24, .16, D + .26, p.x, p.h + .06, 0, .03).box('#8d8a86', p.w - .1, .06, D - .1, p.x, p.h + .15, 0, .01);
          k.box('#b9b4ab', .5, .3, .42, p.x + p.w * .22, p.h + .3, -.25, .03).cyl('#7d7a76', .13, .13, .05, p.x + p.w * .22, p.h + .47, -.25).box(DARK, .45, .16, .3, p.x - p.w * .25, p.h + .24, .2, .02).ball('#6f9156', .15, p.x - p.w * .3, p.h + .38, .2).ball('#5f7f4a', .13, p.x - p.w * .18, p.h + .36, .22);
        } else {
          var rise = 1.0, half = D / 2 + .22, len = Math.hypot(rise, half), ang = Math.atan2(rise, half), rows = 6;
          k.tri(skin[0], D, rise * .86, .07, x0 + .02, p.h, 0).tri(skin[0], D, rise * .86, .07, x0 + p.w - .09, p.h, 0);
          [1, -1].forEach(function (side) {
            for (var r = 0; r < rows; r++) {
              var t = (r + .5) / rows, c = new T3.Color(skin[1]).multiplyScalar(r % 2 ? 1 : 1.16).getStyle();
              k.box(c, p.w + .34, .06, len / rows + .05, p.x, p.h + t * rise + .03, side * half * (1 - t), .016, side * ang);
            }
          });
          k.box(skin[1], p.w + .36, .08, .12, p.x, p.h + rise + .05, 0, .03);
          k.box('#a45a3f', .3, .78, .3, p.x + p.w * .27, p.h + .78, -.3, .02).box('#d9cdb9', .38, .07, .38, p.x + p.w * .27, p.h + 1.18, -.3, .02);
          if (b.smoke) for (var pu = 0; pu < 3; pu++) puffs.push({ x: p.x + p.w * .27, y: p.h + 1.3, z: -.3, o: pu / 3 });
        }
        /* the front door, on the bit of front wall that stays */
        k.box(skin[0], .62, H - .02, T, x0 + .33, H / 2 + T / 2, D / 2 - .04, .012).box(CREAM, .46, .94, .05, x0 + .35, .55, D / 2 + .01, .015).box(door, .37, .86, .06, x0 + .35, .53, D / 2 + .02, .02);
        k.box('#f0d39a', .2, .2, .02, x0 + .35, .78, D / 2 + .052, .01).ball('#f3cf72', .025, x0 + .48, .5, D / 2 + .075).box(door, .62, .05, .3, x0 + .35, 1.1, D / 2 + .15, .02, .22).box('#b7a88f', .56, .09, .34, x0 + .35, .05, D / 2 + .19, .02);

        b.rooms.forEach(function (room, i) {
          var cells = p.units[i]; if (!cells) return;
          var rk = Kit(T3), gk = Kit(T3), bk = Kit(T3), x1 = 1e9, x2 = -1e9, y1 = 1e9, y2 = -1e9;
          cells.forEach(function (c, j) {
            var cx = x0 + T + (c[0] + .5) * W, cy = c[1] * H + T, bz = -D / 2 + T / 2, paper = PAPER[(i * 2 + j + b.name.length) % PAPER.length];
            taken[c[0] + ',' + c[1]] = 1;
            x1 = Math.min(x1, cx - W / 2); x2 = Math.max(x2, cx + W / 2); y1 = Math.min(y1, cy); y2 = Math.max(y2, cy + H - T);
            rk.box(room.vacant ? '#d9cdb9' : c[2] === 'bath' || c[2] === 'kitchen' ? '#d7cbb8' : '#bb8d5c', W - .02, .02, D - .1, cx, cy + .008, 0, .005);
            if (c[2] !== 'bath' && c[2] !== 'kitchen') for (var pl = 1; pl < 6; pl++) rk.box('#a57848', W - .04, .004, .012, cx, cy + .02, -D / 2 + pl * D / 6, .002);
            rk.box(room.vacant ? '#ebe5da' : paper, W - .02, H - T - .01, .03, cx, cy + (H - T) / 2, bz + .03, .005).box(CREAM, W - .04, .07, .03, cx, cy + .04, bz + .05, .008);
            if (c[0]) rk.box('#efe4d1', .06, H - T - .01, D * .62, cx - W / 2, cy + (H - T) / 2, -D * .17, .01);
            /* window in the back wall */
            var wx = cx + (c[2] === 'living' ? .32 : c[2] === 'bed' ? .24 : c[2] === 'bath' ? -.25 : .05);
            rk.box(CREAM, .46, .5, .04, wx, cy + .86, bz + .05, .012).box(night ? '#3d4f6b' : '#bfe0ee', .38, .42, .04, wx, cy + .86, bz + .058, .006).box(CREAM, .025, .42, .03, wx, cy + .86, bz + .075, .004).box(CREAM, .38, .025, .03, wx, cy + .86, bz + .075, .004);
            if (room.vacant) { if (!j) rk.box('#c79a63', .34, .28, .3, cx + .1, cy + .15, .05, .015).box('#b98a52', .26, .2, .24, cx + .14, cy + .39, .04, .015).box('#c79a63', .3, .22, .28, cx + .5, cy + .12, .2, .015); }
            else furnish(rk, c[2], cx, cy, i + j + b.name.length, door);
            /* ceiling lamp and its light on the wall */
            rk.cyl(DARK, .008, .008, .2, cx, cy + H - T - .1, .12).cyl('#e6c98f', .05, .14, .11, cx, cy + H - T - .24, .12);
            bk.ball('#ffffff', .055, cx, cy + H - T - .3, .12);
            gk.plane('#ffffff', W - .06, H - T - .04, cx, cy + (H - T) / 2, bz + .1);
          });
          if (room.repairs) ladder(rk, x2 - .62, y1 + .01, room.urgent);
          if (room.unread) rk.box('#fffdf8', .24, .015, .16, x1 + .9, y1 + .03, .66, .005, 0, .3).box('#b4502a', .06, .018, .05, x1 + .9, y1 + .036, .66, .005, 0, .3);
          var mat = solid.clone(), bulb = new T3.MeshBasicMaterial(), glow = new T3.MeshBasicMaterial({ map: glowTex, transparent: true, blending: T3.AdditiveBlending, depthWrite: false });
          var u = { mat: mat, bulb: bulb, glow: glow, box: [x1, y1, x2, y2], lit: null, room: room };
          mesh(rk.build(), mat, true, true); mesh(bk.build(), bulb); u.gm = mesh(gk.build(true), glow);
          var hit = new T3.Mesh(new T3.BoxGeometry(x2 - x1, y2 - y1, D), solid); hit.position.set((x1 + x2) / 2, (y1 + y2) / 2, 0); hit.visible = false; hit.userData.id = room.id;
          scene.add(hit); ctx.pickables.push(hit);
          u.mark = new T3.Sprite(mark(room.state)); u.mark.scale.setScalar(.36); u.mark.position.set(x2 - .24, y2 - .22, D / 2 + .1); u.mark.renderOrder = 5; scene.add(u.mark);
          if (room.repairs) { var w = new T3.Sprite(mark(room.urgent ? 'urgent' : 'wrench')); w.scale.setScalar(.36); w.position.set(x2 - .62, y2 - .22, D / 2 + .1); w.renderOrder = 5; scene.add(w); }
          units[room.id] = u;
        });
        mesh(k.build(), solid, true, true);
      });

      /* chimney smoke only for places that make money */
      var smokes = puffs.map(function (q) { var m = new T3.Mesh(new T3.SphereGeometry(.12, 12, 8), new T3.MeshStandardMaterial({ color: '#f4ede2', transparent: true, opacity: 0, roughness: 1 })); scene.add(m); q.m = m; return q; });
      /* the chosen unit: a frame around its opening */
      var fm = new T3.MeshBasicMaterial({ color: '#ffc94d' }), frame = new T3.Group(); scene.add(frame);
      function choose(id) {
        frame.children.slice().forEach(function (c) { frame.remove(c); c.geometry.dispose(); });
        var u = units[id]; if (!u) return;
        var b = u.box, t = .075, w = b[2] - b[0], h = b[3] - b[1], cx = (b[0] + b[2]) / 2, cy = (b[1] + b[3]) / 2, kk = Kit(T3);
        kk.box('#ffffff', w + t, t, t, cx, b[1], 0, .02).box('#ffffff', w + t, t, t, cx, b[3], 0, .02).box('#ffffff', t, h, t, b[0], cy, 0, .02).box('#ffffff', t, h, t, b[2], cy, 0, .02);
        var m = new T3.Mesh(kk.build(), fm); m.position.z = D / 2 + .03; frame.add(m);
      }
      function light(u, amount) {   // amount 0..1 towards the unit's state
        var to = TINT[u.room.state] || TINT.none, k2 = night ? (.8 + .5 * GLOW[u.room.state]) : 1, from = u.from || [to[0], to[1], to[2], GLOW[u.room.state]], g = GLOW[u.room.state] || 0;
        u.now = [0, 1, 2].map(function (i) { return from[i] + (to[i] - from[i]) * amount; }).concat(from[3] + (g - from[3]) * amount);
        u.mat.color.setRGB(u.now[0] * k2, u.now[1] * k2, u.now[2] * k2); u.glow.opacity = u.now[3] * (night ? .95 : .6); u.gm.visible = u.now[3] > .01;
      }
      Object.keys(units).forEach(function (id) { var u = units[id]; light(u, 1); u.bulb.color.set(BULB[u.room.state] || BULB.none); });
      choose(data.selected);

      var cam = ctx.camera, dist = 12, mid = L.top * .46, az = .1, want = .1, el = ctx.el;
      function aim() { var e = .2; cam.position.set(Math.sin(az) * dist * Math.cos(e), mid + Math.sin(e) * dist, Math.cos(az) * dist * Math.cos(e)); cam.lookAt(0, mid - .2, 0); }
      function move(ev) { if (ev.pointerType === 'touch') return; var r = el.getBoundingClientRect(); want = .1 - ((ev.clientX - r.left) / r.width - .5) * .45; }
      function away() { want = .1; }
      el.addEventListener('pointermove', move); el.addEventListener('pointerleave', away);
      var api = {
        frame: function (t, dt) {
          az += (want + Math.sin(t * .25) * .025 - az) * Math.min(1, dt * 3); aim();
          Object.keys(units).forEach(function (id) { var u = units[id]; if (u.lit != null) { u.lit = Math.min(1, u.lit + dt * 1.6); light(u, 1 - Math.pow(1 - u.lit, 3)); if (u.lit >= 1) u.lit = null; } });
          smokes.forEach(function (q) { var a = (t * .16 + q.o) % 1; q.m.position.set(q.x + a * .35 + Math.sin(a * 5 + q.o * 6) * .05, q.y + a * 1.1, q.z); q.m.scale.setScalar(.6 + a * 1.5); q.m.material.opacity = Math.sin(a * Math.PI) * .5; });
          el.__glDraws = R.info.render.calls;
        },
        resize: function (w, h) {
          var v = Math.tan(cam.fov * Math.PI / 360), a = w / h;
          dist = Math.max((L.top + 2.1) / 2 / v, (L.w + (a < 1.2 ? 1.2 : 2.3)) / 2 / (v * a)) * 1.02 + 1.5; aim();
        },
        pick: function (o) { if (onPick) onPick(o.userData.id); },
        dispose: function () { el.removeEventListener('pointermove', move); el.removeEventListener('pointerleave', away); Object.keys(mats).forEach(function (n) { mats[n].map.dispose(); mats[n].dispose(); }); },
        set: function (d, still) {   // same units, new states
          d.buildings.forEach(function (b) { b.rooms.forEach(function (r) {
            var u = units[r.id]; if (!u || u.room.state === r.state) { if (u) u.room = r; return; }
            u.from = u.now; u.room = r; u.bulb.color.set(BULB[r.state] || BULB.none); u.mark.material = mark(r.state);
            if (still) light(u, 1); else u.lit = 0;
          }); });
          choose(d.selected);
        }
      };
      ctx.api = api; return api;
    };
  }
  function shape(d) { return JSON.stringify([document.documentElement.classList.contains('ui-dark'), d.buildings.map(function (b) { return [b.id, b.kind, b.door, !!b.smoke, b.rooms.map(function (r) { return [r.id, r.vacant, r.repairs > 0, r.urgent, r.unread > 0]; })]; })]); }

  function mount(el, data, onPick) {
    var was = shape(data), last = data, h = window.ND ? ND.stage(el, { fov: 26, build: build(data, onPick) }) : null, mo = null;
    var api = {
      update: function (d) {
        last = d;
        if (h && shape(d) === was) { if (h.ctx && h.ctx.api) { h.ctx.api.set(d, ND.calm()); h.redraw(); return; } }
        if (h) h.dispose(); el.classList.remove('nd-on'); was = shape(d); h = window.ND ? ND.stage(el, { fov: 26, build: build(d, onPick) }) : null;
      },
      dispose: function () { if (mo) mo.disconnect(); if (h) h.dispose(); }
    };
    mo = new MutationObserver(function () { if (!el.isConnected) return mo.disconnect(); if (shape(last) !== was) api.update(last); });  // light/dark switched
    mo.observe(document.documentElement, { attributes: true, attributeFilter: ['class'] });
    return api;
  }

  /* ---------------------------------------------------------------- the still version */
  function still(data) {
    var L = layout(data), S = 60, w = (L.w + 1.6) * S, h = (L.top + .5) * S, o = '', y = function (v) { return h - .25 * S - v * S; };
    var FILL = { paid: '#f7d58f', part: '#ecc98f', due: '#e6d5b8', soon: '#e9dfcd', late: '#6d5f63', vacant: '#dfe3e6', none: '#e9dfcd', lease_set: '#f7d58f', lease_plan: '#ecc98f', lease_wait: '#e6d5b8', lease_act: '#6d5f63', lease_open: '#e9dfcd' };
    function r(x, yy, ww, hh, c, rx) { o += '<rect x="' + x.toFixed(1) + '" y="' + yy.toFixed(1) + '" width="' + ww.toFixed(1) + '" height="' + hh.toFixed(1) + '" rx="' + (rx || 2) + '" fill="' + c + '"/>'; }
    L.list.forEach(function (p) {
      var b = p.b, skin = SKIN[b.kind] || SKIN.house, x0 = (p.x - p.w / 2 + L.w / 2 + .8) * S, pw = p.w * S;
      r(x0, y(p.h), pw, p.h * S, skin[0], 3);
      if (p.flat) r(x0 - 6, y(p.h) - 9, pw + 12, 11, skin[1], 3);
      else o += '<path d="M' + (x0 - 10) + ' ' + y(p.h) + 'L' + (x0 + 14) + ' ' + y(p.h + 1) + 'H' + (x0 + pw - 14) + 'L' + (x0 + pw + 10) + ' ' + y(p.h) + 'Z" fill="' + skin[1] + '"/>';
      b.rooms.forEach(function (room, i) {
        (p.units[i] || []).forEach(function (c) { r(x0 + (T + c[0] * W + .03) * S, y(c[1] * H + H), (W - .06) * S, (H - T) * S, FILL[room.state] || FILL.none); });
        var c0 = (p.units[i] || [])[0]; if (!c0) return;
        o += '<circle cx="' + (x0 + (T + c0[0] * W + .25) * S).toFixed(1) + '" cy="' + (y(c0[1] * H + H) + 15).toFixed(1) + '" r="8" fill="' + MARK[room.state][0] + '"/>';
      });
      p.closed.forEach(function (c) { r(x0 + (T + c[0] * W + .3) * S, y(c[1] * H + 1.1), .5 * S, .7 * S, '#9fbccb'); r(x0 + (T + c[0] * W + 1.1) * S, y(c[1] * H + 1.1), .5 * S, .7 * S, '#9fbccb'); });
      r(x0 + .15 * S, y(.95), .36 * S, .95 * S, DOORS[b.door] || DOORS.red, 3);
    });
    r(0, h - .25 * S, w, .25 * S, '#93a96b', 8);
    return '<svg viewBox="0 0 ' + w.toFixed(0) + ' ' + h.toFixed(0) + '" preserveAspectRatio="xMidYMax meet" width="100%" height="100%" aria-hidden="true">' + o + '</svg>';
  }
  window.GLScene = { mount: mount, still: still };
})();

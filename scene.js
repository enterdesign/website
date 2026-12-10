import * as THREE from './vendor/three/three.module.js';
import { RoomEnvironment } from './vendor/three/RoomEnvironment.js';

/* ------------------------------------------------------------------
   Olimotion: a cylinder being made, driven by scroll.
   Phases (share of scroll): design .00-.12 | turning .12-.38 |
   deep hole drilling .38-.60 | assembly .60-.82 | testing .82-1
------------------------------------------------------------------- */
const $ = (s) => document.querySelector(s);
const clamp = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v));
const lerp = (a, b, t) => a + (b - a) * t;
const sstep = (a, b, v) => { const t = clamp((v - a) / (b - a)); return t * t * (3 - 2 * t); };
const range = (v, a, b) => clamp((v - a) / (b - a));
const ease = (t) => 1 - Math.pow(1 - t, 3);

const L = 3, R0 = 1.0, R1 = 0.8, BORE = 0.62, E = 0.004;
const BOUNDS = [0, 0.12, 0.38, 0.60, 0.82, 1];

const story = $('#story');
const stage = $('.stage');
const canvas = $('#gl');
const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
const fixedP = new URLSearchParams(location.search).get('p');

let renderer;
try {
  renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true, powerPreference: 'high-performance' });
} catch (e) {
  document.documentElement.classList.add('no-webgl');
  throw e;
}
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.05;
renderer.localClippingEnabled = true;
renderer.setClearColor(0x000000, 0);

const scene = new THREE.Scene();
const pmrem = new THREE.PMREMGenerator(renderer);
scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;

const camera = new THREE.PerspectiveCamera(30, 1, 0.1, 100);
const key = new THREE.DirectionalLight(0xfff1e0, 2.2); key.position.set(3, 6, 5); scene.add(key);
const rim = new THREE.DirectionalLight(0x7fb8e8, 1.6); rim.position.set(-5, 2, -4); scene.add(rim);

/* ---------------- materials ---------------- */
function brushed(w = 512, h = 8, lo = 150, hi = 225) {
  const c = document.createElement('canvas'); c.width = w; c.height = h;
  const g = c.getContext('2d');
  for (let x = 0; x < w; x++) { const v = lo + Math.random() * (hi - lo); g.fillStyle = `rgb(${v},${v},${v})`; g.fillRect(x, 0, 1, h); }
  const t = new THREE.CanvasTexture(c); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.colorSpace = THREE.SRGBColorSpace; return t;
}
function bands() {
  const c = document.createElement('canvas'); c.width = 64; c.height = 4;
  const g = c.getContext('2d'); g.fillStyle = '#c9d3dc'; g.fillRect(0, 0, 64, 4); g.fillStyle = '#2a3b4a'; g.fillRect(0, 0, 16, 4);
  const t = new THREE.CanvasTexture(c); t.wrapS = THREE.RepeatWrapping; t.colorSpace = THREE.SRGBColorSpace; return t;
}
const cutPlane = new THREE.Plane(new THREE.Vector3(0, 0, -1), 3);
const wpMat = new THREE.MeshStandardMaterial({ color: 0xffffff, map: brushed(), metalness: 1, roughness: 0.34, vertexColors: true, side: THREE.DoubleSide, clippingPlanes: [cutPlane], transparent: true });
const steel = new THREE.MeshStandardMaterial({ color: 0xaeb8c2, metalness: 1, roughness: 0.3 });
const chrome = new THREE.MeshStandardMaterial({ color: 0xf0f5f9, metalness: 1, roughness: 0.12 });
const dark = new THREE.MeshStandardMaterial({ color: 0x1c2b3a, metalness: 0.7, roughness: 0.5 });
const orange = new THREE.MeshStandardMaterial({ color: 0xff6a1a, metalness: 0.3, roughness: 0.4, emissive: 0xff3a00, emissiveIntensity: 0.25 });
const capMat = new THREE.MeshStandardMaterial({ color: 0xb4bfca, metalness: 1, roughness: 0.3 });
const drillMat = new THREE.MeshStandardMaterial({ color: 0xffffff, map: bands(), metalness: 1, roughness: 0.25 });

/* ---------------- workpiece (lathe geometry, axis = world X) ---------------- */
const wpPivot = new THREE.Group(); wpPivot.rotation.z = -Math.PI / 2; scene.add(wpPivot);
const wp = new THREE.Mesh(new THREE.BufferGeometry(), wpMat); wpPivot.add(wp);
let wpKey = '';

function setProfile(points, tints) {
  const g = new THREE.LatheGeometry(points, 72);
  const n = points.length, count = g.attributes.position.count, col = new Float32Array(count * 3);
  for (let i = 0; i < count; i++) { const t = tints[i % n]; col[i * 3] = col[i * 3 + 1] = col[i * 3 + 2] = t; }
  g.setAttribute('color', new THREE.BufferAttribute(col, 3));
  wp.geometry.dispose(); wp.geometry = g;
}
function turnProfile(toolY) {
  const pts = [], tint = [], V = THREE.Vector2;
  const rAt = (y) => lerp(R1, R0, sstep(toolY - 0.06, toolY + 0.06, y));
  const tAt = (y) => lerp(1, 0.42, sstep(toolY - 0.06, toolY + 0.06, y));
  pts.push(new V(0, -L)); tint.push(tAt(-L));
  pts.push(new V(rAt(-L) - E, -L)); tint.push(tAt(-L));
  const N = 110;
  for (let i = 0; i <= N; i++) { const y = lerp(-L + E, L - E, i / N); pts.push(new V(rAt(y), y)); tint.push(tAt(y)); }
  pts.push(new V(rAt(L) - E, L)); tint.push(tAt(L));
  pts.push(new V(0, L)); tint.push(tAt(L));
  setProfile(pts, tint);
}
function drillProfile(dy) {
  const V = THREE.Vector2, p = [];
  const through = dy >= L - 0.02;
  p.push(new V(BORE + E, -L), new V(R1 - E, -L), new V(R1, -L + E), new V(R1, L - E), new V(R1 - E, L));
  if (through) p.push(new V(BORE + E, L), new V(BORE, L - E));
  else {
    const d = Math.max(dy, -L + 3 * E);
    p.push(new V(0, L), new V(0, d), new V(BORE - E, d), new V(BORE, d - E));
  }
  p.push(new V(BORE, -L + E), new V(BORE + E, -L));
  setProfile(p, p.map(() => 1));
}

/* ---------------- CNC machine pieces ---------------- */
const chuck = new THREE.Group();
{ const b = new THREE.Mesh(new THREE.CylinderGeometry(1.55, 1.55, 0.9, 48), dark); b.rotation.z = Math.PI / 2; chuck.add(b);
  for (let i = 0; i < 3; i++) { const j = new THREE.Mesh(new THREE.BoxGeometry(0.7, 0.5, 0.45), dark); const a = i * 2.094 + 0.5; j.position.set(-0.55, Math.cos(a) * 1.05, Math.sin(a) * 1.05); j.rotation.x = -a; chuck.add(j); } }
chuck.position.x = L + 0.55; scene.add(chuck);

const tool = new THREE.Group();
{ const holder = new THREE.Mesh(new THREE.BoxGeometry(0.5, 2.2, 0.7), dark); holder.position.y = 1.35; tool.add(holder);
  const neck = new THREE.Mesh(new THREE.BoxGeometry(0.34, 0.5, 0.5), steel); neck.position.y = 0.25; tool.add(neck);
  const ins = new THREE.Mesh(new THREE.BoxGeometry(0.26, 0.14, 0.34), orange); ins.position.set(0.04, 0.03, 0); tool.add(ins); }
tool.visible = false; scene.add(tool);

const drill = new THREE.Group();
{ const body = new THREE.Mesh(new THREE.CylinderGeometry(BORE * 0.93, BORE * 0.93, 9, 32), drillMat); body.rotation.z = Math.PI / 2; body.position.x = -4.5; drill.add(body);
  const tip = new THREE.Mesh(new THREE.CylinderGeometry(BORE * 0.95, BORE * 0.95, 0.28, 32), orange); tip.rotation.z = Math.PI / 2; tip.position.x = -0.1; drill.add(tip);
  drill.userData.parts = [body]; }
drill.visible = false; scene.add(drill);

/* ---------------- cylinder parts ---------------- */
const rodGroup = new THREE.Group(); scene.add(rodGroup);
const piston = new THREE.Mesh(new THREE.CylinderGeometry(0.6, 0.6, 0.42, 40), steel); piston.rotation.z = Math.PI / 2; rodGroup.add(piston);
for (const dx of [-0.13, 0.13]) { const s = new THREE.Mesh(new THREE.TorusGeometry(0.6, 0.05, 12, 48), orange); s.rotation.y = Math.PI / 2; s.position.x = dx; rodGroup.add(s); }
const ROD_LEN = 5.6;
const rod = new THREE.Mesh(new THREE.CylinderGeometry(0.28, 0.28, ROD_LEN, 32), chrome); rod.rotation.z = Math.PI / 2; rod.position.x = ROD_LEN / 2; rodGroup.add(rod);
const eye = new THREE.Mesh(new THREE.TorusGeometry(0.3, 0.13, 16, 32), steel); eye.position.x = ROD_LEN + 0.38; rodGroup.add(eye);
rodGroup.visible = false;

const capL = new THREE.Mesh(new THREE.CylinderGeometry(0.97, 0.97, 0.46, 48), capMat); capL.rotation.z = Math.PI / 2; scene.add(capL);
const capRGeo = new THREE.LatheGeometry([new THREE.Vector2(0.3, -0.23), new THREE.Vector2(0.97, -0.23), new THREE.Vector2(0.97, 0.23), new THREE.Vector2(0.3, 0.23)], 48);
const capR = new THREE.Mesh(capRGeo, capMat); capR.rotation.z = -Math.PI / 2; scene.add(capR);
capL.visible = capR.visible = false;

const oilMat = new THREE.MeshBasicMaterial({ color: 0xff6a1a, transparent: true, opacity: 0, depthWrite: false, blending: THREE.AdditiveBlending, side: THREE.DoubleSide, clippingPlanes: [cutPlane] });
const oil = new THREE.Mesh(new THREE.CylinderGeometry(BORE - 0.01, BORE - 0.01, 1, 40), oilMat); oil.rotation.z = Math.PI / 2; scene.add(oil); oil.visible = false;

/* blueprint ghost of the finished cylinder (design phase) */
const ghost = new THREE.Group(); scene.add(ghost);
{ const lm = new THREE.LineBasicMaterial({ color: 0x7fb8e8, transparent: true, opacity: 0.9 });
  const add = (geo, x) => { const m = new THREE.LineSegments(new THREE.EdgesGeometry(geo, 1), lm); m.rotation.z = Math.PI / 2; m.position.x = x; ghost.add(m); };
  add(new THREE.CylinderGeometry(R1, R1, 2 * L, 28), 0);
  add(new THREE.CylinderGeometry(0.97, 0.97, 0.46, 28), -L - 0.2);
  add(new THREE.CylinderGeometry(0.97, 0.97, 0.46, 28), L + 0.2);
  add(new THREE.CylinderGeometry(0.28, 0.28, ROD_LEN, 16), 1.6);
  add(new THREE.CylinderGeometry(0.6, 0.6, 0.42, 24), -1.2);
  ghost.userData.mat = lm; }

/* ---------------- chips / coolant ---------------- */
const NP = 360, pPos = new Float32Array(NP * 3), pVel = new Float32Array(NP * 3), pLife = new Float32Array(NP), pCol = new Float32Array(NP * 3), pBase = new Float32Array(NP * 3), pGrav = new Float32Array(NP);
for (let i = 0; i < NP; i++) pPos[i * 3 + 1] = -100;
const pGeo = new THREE.BufferGeometry();
pGeo.setAttribute('position', new THREE.BufferAttribute(pPos, 3));
pGeo.setAttribute('color', new THREE.BufferAttribute(pCol, 3));
const dot = (() => { const c = document.createElement('canvas'); c.width = c.height = 32; const g = c.getContext('2d'); const r = g.createRadialGradient(16, 16, 0, 16, 16, 16); r.addColorStop(0, '#fff'); r.addColorStop(0.5, '#fff'); r.addColorStop(1, '#0000'); g.fillStyle = r; g.fillRect(0, 0, 32, 32); return new THREE.CanvasTexture(c); })();
const parts = new THREE.Points(pGeo, new THREE.PointsMaterial({ map: dot, size: 0.09, vertexColors: true, transparent: true, blending: THREE.AdditiveBlending, depthWrite: false, sizeAttenuation: true }));
parts.frustumCulled = false; scene.add(parts);
let pi = 0;
function spawn(x, y, z, vx, vy, vz, life, r, g, b, grav) {
  const i = pi; pi = (pi + 1) % NP;
  pPos.set([x, y, z], i * 3); pVel.set([vx, vy, vz], i * 3); pLife[i] = life; pBase.set([r, g, b], i * 3); pGrav[i] = grav; pCol.set([r, g, b], i * 3);
}
function stepParticles(dt) {
  for (let i = 0; i < NP; i++) {
    if (pLife[i] <= 0) { pPos[i * 3 + 1] = -100; continue; }
    pLife[i] -= dt; pVel[i * 3 + 1] -= pGrav[i] * dt;
    pPos[i * 3] += pVel[i * 3] * dt; pPos[i * 3 + 1] += pVel[i * 3 + 1] * dt; pPos[i * 3 + 2] += pVel[i * 3 + 2] * dt;
    const f = clamp(pLife[i] * 1.6);
    pCol[i * 3] = pBase[i * 3] * f; pCol[i * 3 + 1] = pBase[i * 3 + 1] * f; pCol[i * 3 + 2] = pBase[i * 3 + 2] * f;
  }
  pGeo.attributes.position.needsUpdate = true; pGeo.attributes.color.needsUpdate = true;
}

/* ---------------- camera path ---------------- */
const KEYS = [
  [0.00, [6.5, 3.2, 15.5], [0.2, 0, 0]],
  [0.11, [6.5, 3.2, 15.5], [0.2, 0, 0]],
  [0.19, [1.5, 2.8, 10.5], [0.8, 0.1, 0]],
  [0.35, [2.5, 2.6, 10.5], [1.2, 0.1, 0]],
  [0.43, [-1.5, 1.8, 10.0], [0, 0, 0]],
  [0.57, [-1.5, 1.8, 10.0], [0, 0, 0]],
  [0.67, [3.0, 3.6, 15.5], [1.2, 0, 0]],
  [0.80, [3.0, 3.6, 15.5], [1.2, 0, 0]],
  [0.89, [3.5, 2.2, 12.5], [1.3, 0, 0]],
  [1.00, [3.5, 2.2, 12.5], [1.3, 0, 0]],
];
const camPos = new THREE.Vector3(), camTgt = new THREE.Vector3();
function camAt(p) {
  let i = 0; while (i < KEYS.length - 2 && p > KEYS[i + 1][0]) i++;
  const a = KEYS[i], b = KEYS[i + 1], t = sstep(a[0], b[0], p);
  camPos.set(lerp(a[1][0], b[1][0], t), lerp(a[1][1], b[1][1], t), lerp(a[1][2], b[1][2], t));
  camTgt.set(lerp(a[2][0], b[2][0], t), lerp(a[2][1], b[2][1], t), lerp(a[2][2], b[2][2], t));
}

/* ---------------- HUD ---------------- */
const STEPS = [
  { t: 'Design', x: 'In-house CAD design. Standard and bespoke cylinders both start as a drawing.', d: 'CAD' },
  { t: 'Turning', x: 'CNC machining. Bar stock is turned to size, chips flying, on our own CNC equipment.', d: 'CNC machining' },
  { t: 'Deep hole drilling', x: 'Gun drilling cuts the bore. Holes from 2 mm to 100 mm in diameter, in small batches or high volume.', d: 'Ø 2 to 100 mm' },
  { t: 'Assembly', x: 'Barrel, piston, seals, rod and end caps come together into the finished cylinder.', d: 'Piston, seals, rod, end caps' },
  { t: 'Testing', x: 'Pressure, leakage and durability tests check performance and safety before the cylinder ships.', d: 'Pressure · Leakage · Durability' },
];
const card = $('#card'), cardN = $('#card-n'), cardT = $('#card-title'), cardX = $('#card-text'), cardD = $('#card-data');
const rail = [...document.querySelectorAll('#rail li')];
const railEl = $('#rail'), intro = $('#intro'), gcode = $('#gcode'), gauge = $('#gauge'), needle = $('#needle');
const tests = [...document.querySelectorAll('#tests li')];
{ const ticks = $('#ticks'); let s = ''; for (let i = 0; i <= 10; i++) { const a = (-120 + i * 24) * Math.PI / 180, x1 = 100 + Math.sin(a) * 74, y1 = 100 - Math.cos(a) * 74, x2 = 100 + Math.sin(a) * 84, y2 = 100 - Math.cos(a) * 84; s += `<line x1="${x1.toFixed(1)}" y1="${y1.toFixed(1)}" x2="${x2.toFixed(1)}" y2="${y2.toFixed(1)}"/>`; } ticks.innerHTML = s; }
let shownPhase = -1;
function setPhase(ph) {
  if (ph === shownPhase) return; shownPhase = ph;
  const s = STEPS[ph];
  cardN.textContent = `${ph + 1} / 5`; cardT.textContent = s.t; cardX.textContent = s.x; cardD.textContent = s.d;
  card.classList.remove('swap'); void card.offsetWidth; card.classList.add('swap');
  rail.forEach((li, i) => { li.classList.toggle('on', i === ph); li.classList.toggle('past', i < ph); });
}
const pad = (n, w) => String(n).padStart(w, '0');
let lastG = '';
function updateGcode(ph, q) {
  const n = Math.floor(q * 48); let out = [];
  const hdr = ['(CYLINDER, DESIGN)', 'O1001 (TURN BARREL OD)', 'O1002 (GUN DRILL BORE)', 'O1003 (ASSEMBLY)', 'O1004 (TEST CYCLE)'][ph];
  out.push(hdr);
  for (let i = Math.max(0, n - 5); i <= n; i++) {
    const N = 'N' + pad(10 + i * 10, 3);
    if (ph === 1) out.push(`${N} G01 Z${(-72 + i * 3).toFixed(1)} X${(R1 * 50).toFixed(1)} F0.15`);
    else if (ph === 2) out.push(`${N} G83 Z${(-72 + i * 3).toFixed(1)} Q4.0 F0.05`);
    else if (ph === 3) out.push(`${N} ${['M98 P2001','(FIT PISTON)','(FIT SEALS)','(FIT ROD)','(FIT END CAPS)','M30'][i % 6]}`);
    else if (ph === 4) out.push(`${N} ${['(PRESSURISE)','(HOLD)','(CHECK LEAKAGE)','(CYCLE)','(CYCLE)','(CYCLE)'][Math.min(i % 6, 5)]}`);
    else out.push(`${N} G00 X0 Z0`);
  }
  const t = out.join('\n'); if (t !== lastG) { gcode.textContent = t; lastG = t; }
}

/* ---------------- main update ---------------- */
let spin = 0, drillSpin = 0, last = performance.now(), cur = 0, target = 0, visible = true;
const mouse = { x: 0, y: 0 };
addEventListener('pointermove', (e) => { mouse.x = e.clientX / innerWidth - 0.5; mouse.y = e.clientY / innerHeight - 0.5; }, { passive: true });

function scrollP() { const r = story.getBoundingClientRect(); const total = story.offsetHeight - stage.offsetHeight; return total > 0 ? clamp(-r.top / total) : 0; }

function update(p, dt) {
  /* phase indexing */
  let ph = 0; for (let i = 1; i < BOUNDS.length - 1; i++) if (p >= BOUNDS[i]) ph = i;
  const q = range(p, BOUNDS[ph], BOUNDS[ph + 1]);
  setPhase(ph); updateGcode(ph, q);
  intro.style.opacity = String(1 - sstep(0.035, 0.1, p)); intro.style.visibility = p > 0.11 ? 'hidden' : 'visible';
  card.style.opacity = String(sstep(0.07, 0.12, p));
  card.style.pointerEvents = p < 0.1 ? 'none' : 'auto';
  railEl.style.opacity = String(sstep(0.08, 0.13, p)); railEl.style.pointerEvents = p < 0.1 ? 'none' : 'auto';
  setOffset(p);
  gcode.style.opacity = String(sstep(0.1, 0.15, p));
  gauge.classList.toggle('on', ph === 4);

  /* stock / ghost */
  const stockA = sstep(0.07, 0.14, p);
  wpMat.opacity = stockA; wp.visible = stockA > 0.01;
  ghost.userData.mat.opacity = 0.9 * (1 - stockA); ghost.visible = stockA < 0.99;
  ghost.rotation.x = p * 0.5; ghost.position.x = 0;

  /* spin */
  const spinRate = ph === 1 ? 14 : ph === 2 ? 11 : ph === 3 ? 1.5 : 0.8;
  spin += spinRate * dt; wp.rotation.y = spin;
  drillSpin += 18 * dt; drill.children[0].rotation.x = drillSpin;

  /* clipping: reveal cutaway during first part of drilling */
  const cut = p < BOUNDS[2] ? 3 : lerp(3, 0, sstep(0.38, 0.43, p));
  cutPlane.constant = cut;

  /* ---- turning ---- */
  const tq = ph === 1 ? q : p < BOUNDS[1] ? 0 : 1;
  const toolY = lerp(-L, L, ease(range(tq, 0.04, 0.96)));
  tool.visible = ph === 1 || (ph === 0 && false);
  if (tool.visible) {
    const lift = (1 - sstep(0, 0.05, tq)) * 2.4 + sstep(0.96, 1, tq) * 2.4;
    tool.position.set(toolY, R1 + lift - 0.02, 0);
  }
  chuck.position.x = L + 0.55 + (ph >= 3 ? sstep(0.6, 0.66, p) * 9 : 0);
  chuck.rotation.x = spin;
  chuck.visible = chuck.position.x < 10;

  /* ---- workpiece profile ---- */
  let k;
  if (p < BOUNDS[2]) { const ty = Math.round(toolY * 200) / 200; k = 't' + ty; if (k !== wpKey) { turnProfile(ty); wpKey = k; } }
  else {
    const dq = range(p, 0.40, 0.55), dy = lerp(-L, L, ease(dq)); const r = Math.round(dy * 200) / 200;
    k = 'd' + r; if (k !== wpKey) { drillProfile(r); wpKey = k; }
  }

  /* ---- drilling ---- */
  drill.visible = ph === 2;
  if (ph === 2) {
    const dq = range(p, 0.40, 0.55), tip = lerp(-L, L, ease(dq)), retract = sstep(0.55, 0.595, p);
    drill.position.x = tip - retract * 9;
  }

  /* ---- assembly ---- */
  const aq = range(p, 0.60, 0.82);
  const rp = ease(range(aq, 0.0, 0.5)), lc = ease(range(aq, 0.3, 0.75)), rc = ease(range(aq, 0.45, 0.9));
  rodGroup.visible = aq > 0.001 || p > 0.6; capL.visible = aq > 0.3; capR.visible = aq > 0.45;
  /* testing: piston travel */
  const tq2 = range(p, 0.82, 1);
  let pistonX = -1.6, pressure = 0;
  if (p >= 0.82) {
    if (tq2 < 0.3) { pressure = ease(tq2 / 0.3); }
    else if (tq2 < 0.55) { pressure = 1; }
    else { const c = (tq2 - 0.55) / 0.45; pressure = 0.55 + 0.45 * Math.abs(Math.sin(c * Math.PI * 3)); pistonX = lerp(-2.3, 1.1, 0.5 - 0.5 * Math.cos(c * Math.PI * 6)); }
  }
  rodGroup.position.set(pistonX + lerp(11, 0, rp), 0, 0);
  capL.position.set(-L - 0.2 - lerp(5, 0, lc), lerp(3.2, 0, lc), 0);
  capR.position.set(L + 0.2 + lerp(5, 0, rc), lerp(3.2, 0, rc), 0);
  const oilLen = Math.max(0.01, pistonX - 0.21 - (-L));
  oil.visible = p >= 0.82; oil.scale.y = oilLen; oil.position.set(-L + oilLen / 2, 0, 0);
  oilMat.opacity = 0.7 * pressure;

  /* gauge + tests */
  needle.style.transform = `rotate(${lerp(-120, 100, pressure)}deg)`;
  tests[0].classList.toggle('done', tq2 > 0.3);
  tests[1].classList.toggle('done', tq2 > 0.55);
  tests[2].classList.toggle('done', tq2 > 0.98);

  /* ---- particles ---- */
  if (!reduce) {
    if (ph === 1 && tq > 0.05 && tq < 0.96) {
      const n = Math.round(dt * 120);
      for (let i = 0; i < n; i++) spawn(toolY, R1, 0.05, -0.8 + Math.random() * 1.6, 1.2 + Math.random() * 2.4, 0.8 + Math.random() * 2.4, 0.5 + Math.random() * 0.7, 0.9, 0.42 + Math.random() * 0.2, 0.12, 7);
    }
    if (ph === 2 && p > 0.40 && p < 0.57) {
      const n = Math.round(dt * 170);
      for (let i = 0; i < n; i++) {
        const a = Math.random() * 6.283, rr = Math.random() * 0.5, chipsOrCool = Math.random() < 0.3;
        if (chipsOrCool) spawn(-L - 0.05, Math.cos(a) * rr, Math.sin(a) * rr, -1.6 - Math.random() * 2.2, (Math.random() - 0.5) * 1.2, (Math.random() - 0.5) * 1.2 + 0.6, 0.5 + Math.random() * 0.5, 1, 0.55, 0.15, 3);
        else spawn(-L - 0.05, Math.cos(a) * rr, Math.sin(a) * rr, -1.2 - Math.random() * 2.6, (Math.random() - 0.5) * 1.6, (Math.random() - 0.5) * 1.6 + 0.8, 0.6 + Math.random() * 0.6, 0.45, 0.75, 1, 1.5);
      }
    }
    stepParticles(dt);
  }

  /* ---- camera ---- */
  camAt(p);
  const wide = innerWidth / innerHeight < 1;
  const k2 = wide ? 1.5 : 1;
  camera.position.set(camPos.x * k2 + mouse.x * 0.9, camPos.y * (wide ? 1.15 : 1) - mouse.y * 0.5, camPos.z * k2);
  camera.lookAt(camTgt);
  renderer.render(scene, camera);
}

let vw = 1, vh = 1, lastOff = null;
function setOffset(p) {
  if (vw <= 900) { if (lastOff !== 0) { camera.clearViewOffset(); camera.updateProjectionMatrix(); lastOff = 0; } return; }
  const y = Math.round(vh * lerp(-0.27, 0.07, sstep(0.05, 0.13, p)));
  if (y === lastOff) return; lastOff = y;
  camera.setViewOffset(vw, vh, 0, y, vw, vh); camera.updateProjectionMatrix();
}
function resize() {
  const w = stage.clientWidth, h = stage.clientHeight;
  renderer.setSize(w, h, false); camera.aspect = w / h; camera.fov = w / h < 1 ? 58 : 30;
  vw = w; vh = h; lastOff = null; camera.updateProjectionMatrix();
}
new ResizeObserver(resize).observe(stage); resize();
new IntersectionObserver((e) => { visible = e[0].isIntersecting; }, { threshold: 0 }).observe(story);

function frame(now) {
  const dt = Math.min(0.05, (now - last) / 1000); last = now;
  if (visible) {
    if (fixedP !== null) target = clamp(parseFloat(fixedP)); else if (reduce) target = 0.9; else target = scrollP();
    cur += (target - cur) * (fixedP !== null || reduce ? 1 : 1 - Math.pow(0.001, dt));
    update(cur, dt);
  }
  requestAnimationFrame(frame);
}
requestAnimationFrame(frame);
document.documentElement.classList.add('gl-ready');

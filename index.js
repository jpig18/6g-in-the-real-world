// Paint simulated 6G signal on a real street, and compare it with the same street with only its buildings.
import { openModel } from 'https://openstreet3d.org/lib/model.js';

const $ = s => document.querySelector(s), say = $('output');
const [data, buildings] = await Promise.all(['results/signal.json', 'data/buildings.json'].map(async f => (await fetch(f)).json()));   // SNR in dB for every square metre
const street = await openModel($('canvas'), { eye: [-62, 12, 2], look: [-32, 4.5, 0] }), { THREE, scene } = street;
const state = { show: 'difference', band: '12.7' };

const COLD = [[68, 1, 84], [59, 82, 139], [33, 145, 140], [94, 201, 98], [253, 231, 37]], DIFF = [[178, 24, 43], [239, 138, 98], [247, 247, 247], [103, 169, 207], [33, 102, 172]];
const blend = (ramp, t) => { t = Math.max(0, Math.min(.9999, t)) * (ramp.length - 1); const i = t | 0; return ramp[i].map((a, k) => (a + (ramp[i + 1][k] - a) * (t - i)) / 255); };
const value = i => { const b = data.snr[state.band]; return state.show === 'difference' ? b.street[i] - b.box[i] : b[state.show][i]; };

// One flat square per receiver, just above the ground.
const n = data.x.length, at = new Map(data.x.map((x, i) => [`${x},${data.z[i]}`, i])), pos = [], index = [], color = new Float32Array(n * 12);
for (let i = 0; i < n; i++) { for (const [a, b] of [[.03, .03], [.03, .97], [.97, .97], [.97, .03]]) { const x = data.x[i] + a, z = data.z[i] + b; pos.push(x, street.height(x, z) + .04, z); } const k = i * 4; index.push(k, k + 1, k + 2, k, k + 2, k + 3); }
const geo = new THREE.BufferGeometry(); geo.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); geo.setAttribute('color', new THREE.BufferAttribute(color, 3)); geo.setIndex(index);
const sheet = new THREE.Mesh(geo, new THREE.MeshBasicMaterial({ vertexColors: true, transparent: true, opacity: .8, depthWrite: false, toneMapped: false, side: THREE.DoubleSide, polygonOffset: true, polygonOffsetFactor: -4 })); sheet.renderOrder = 40; scene.add(sheet);

// ---- The cell site. Positions, directions and height are the ones in src/simulate.py, from the permit for 49 Davis Square.
const SITE = [{ azimuth: 160, x: 140.03, z: -6.95, elm: true }, { azimuth: 60, x: 140.03, z: -6.95 }, { azimuth: 320, x: 173.57, z: -19.78 }], UP = 17.0, TILT = 12, HALF = 32.5, rad = Math.PI / 180;
const turn = azimuth => (azimuth - 335.4) * rad;                                 // compass direction to an angle from +x towards +z
const site = new THREE.Group(), waves = []; scene.add(site);
const basic = o => new THREE.MeshBasicMaterial({ toneMapped: false, transparent: true, depthWrite: false, side: THREE.DoubleSide, ...o });

// The background model draws this roof too low, so stand the LiDAR height behind the antennas.
const home = buildings.find(b => b.ring.some(([x, y]) => x === 135.59 && y === 2)), block = new THREE.Mesh(new THREE.ExtrudeGeometry(new THREE.Shape(home.ring.map(p => new THREE.Vector2(...p))), { depth: home.top, bevelEnabled: false }), new THREE.MeshLambertMaterial({ color: '#b9aa9b' }));
block.rotation.x = -Math.PI / 2; site.add(block);

for (const s of SITE) {
  const a = turn(s.azimuth), panel = new THREE.Mesh(new THREE.BoxGeometry(.5, 2.4, 1), basic({ color: s.elm ? '#1f6bff' : '#6b7280', depthTest: false })); panel.position.set(s.x, UP, s.z); panel.rotation.y = -a; panel.renderOrder = 60; site.add(panel);
  // Each wave is a piece of a sphere, as wide as the antenna's beam, that grows as it travels.
  const p = [], id = [], rim = [], N = 24, M = 6, at = (i, j) => { const h = a + (i / N * 2 - 1) * HALF * rad, v = (-TILT + (j / M * 2 - 1) * 11) * rad; return [Math.cos(h) * Math.cos(v), Math.sin(v), Math.sin(h) * Math.cos(v)]; };
  for (let i = 0; i <= N; i++) for (let j = 0; j <= M; j++) { p.push(...at(i, j)); if (i < N && j < M) { const k = i * (M + 1) + j; id.push(k, k + 1, k + M + 1, k + 1, k + M + 2, k + M + 1); } }
  for (let i = 0; i <= N; i++) rim.push(...at(i, M)); for (let j = M; j >= 0; j--) rim.push(...at(N, j)); for (let i = N; i >= 0; i--) rim.push(...at(i, 0)); for (let j = 0; j <= M; j++) rim.push(...at(0, j));
  const cap = new THREE.BufferGeometry(), pts = []; for (let i = 0; i < rim.length; i += 3) { const q = new THREE.Vector3(rim[i], rim[i + 1], rim[i + 2]); if (!pts.length || q.distanceTo(pts.at(-1)) > .01) pts.push(q); }
  const path = new THREE.CurvePath(); pts.forEach((q, i) => path.add(new THREE.LineCurve3(q, pts[(i + 1) % pts.length]))); const edge = new THREE.TubeGeometry(path, 160, .0045, 5, true); cap.setAttribute('position', new THREE.Float32BufferAttribute(p, 3)); cap.setIndex(id);
  for (let k = 0; k < 5; k++) { const w = new THREE.Group(), color = s.elm ? '#1f6bff' : '#8b93a1'; w.add(new THREE.Mesh(cap, basic({ color })), new THREE.Mesh(edge, basic({ color }))); for (const o of w.children) { o.frustumCulled = false; o.renderOrder = 55; } w.position.set(s.x, UP, s.z); site.add(w); waves.push({ w, phase: k / 5, reach: s.elm ? 150 : 70 }); }
}
let clock = .1; const still = matchMedia('(prefers-reduced-motion: reduce)').matches;
function spread(dt) { clock += dt / 7; for (const { w, phase, reach } of waves) { const t = (clock + phase) % 1, k = Math.min(1, t * 6) * (1 - t) ** .7; w.scale.setScalar(2 + t * reach); w.children[0].material.opacity = .2 * k; w.children[1].material.opacity = .9 * k; } }
spread(0); street.onFrame(dt => { if (still || !site.visible) return false; spread(dt); });
const wipe = () => { street.clear(); if (site.visible) street.label([140.03, UP + 5, -6.95], 'Antenna'); };

// The map: buildings, the block, and which way each antenna points.
const wedge = ({ azimuth, x, z }, r) => { const a = turn(azimuth), e = d => `${(x + r * Math.cos(a + d * rad)).toFixed(1)} ${(z + r * Math.sin(a + d * rad)).toFixed(1)}`; return `M${x} ${z}L${e(-HALF)}A${r} ${r} 0 0 1 ${e(HALF)}Z`; };
$('svg').innerHTML = `<g fill="#d5d5d1">${buildings.map(b => `<path d="M${b.ring.map(([x, y]) => `${x} ${-y}`).join('L')}Z"/>`).join('')}</g><rect x="-88" y="-8" width="132" height="16" rx="3" fill="#0aa37f" opacity=".35"/>
  ${SITE.map(s => `<path d="${wedge(s, s.elm ? 232 : 38)}" fill="${s.elm ? '#1f6bff' : '#6b7280'}" opacity=".42"/>`).join('')}${SITE.map(s => `<circle cx="${s.x}" cy="${s.z}" r="3.4" fill="#111" stroke="#fff" stroke-width="1.2"/>`).join('')}
  <circle id="here" r="4" fill="#f0392b" stroke="#fff" stroke-width="1.5" visibility="hidden"/><text x="-22" y="4" text-anchor="middle">Elm Street</text>
  <g transform="translate(-82 -46) rotate(${-335.4 + 90})"><path d="M0 -9L4 5L0 2L-4 5Z" fill="#111"/></g><text x="-71" y="-42">N</text>`;

function paint() {
  const diff = state.show === 'difference', [lo, hi] = diff ? [-15, 15] : data.range[state.band], ramp = diff ? DIFF : COLD, c = new THREE.Color();
  for (let i = 0; i < n; i++) { c.setRGB(...blend(ramp, (value(i) - lo) / (hi - lo)), THREE.SRGBColorSpace); for (let k = 0; k < 4; k++) c.toArray(color, i * 12 + k * 3); }
  geo.attributes.color.needsUpdate = true; street.redraw();
  $('.key').style.background = `linear-gradient(90deg, ${ramp.map(q => `rgb(${q})`)})`; const [a, b] = document.querySelectorAll('.ends span');
  a.textContent = diff ? 'Weaker in the 3D street' : `${lo} dB`; b.textContent = diff ? 'Stronger' : `${hi} dB`;
  wipe(); $('#here').setAttribute('visibility', 'hidden');
  say.textContent = `On ${Math.round(data.over6[state.band])}% of the sidewalk the two differ by more than 6 dB. Click the street to compare a spot.`;
}
for (const [key, options] of [['show', [['box', 'Buildings'], ['street', '3D street'], ['difference', 'Difference']]], ['band', [['3.5', '3.5 GHz'], ['12.7', '12.7 GHz'], ['28', '28 GHz']]]]) {
  const row = $('.actions').appendChild(document.createElement('div'));
  for (const [v, text] of options) { const b = row.appendChild(document.createElement('button')); b.textContent = text; b.setAttribute('aria-pressed', state[key] === v); b.onclick = () => { state[key] = v; for (const o of row.children) o.setAttribute('aria-pressed', o === b); paint(); }; }
}
street.onClick((x, z) => {
  const i = at.get(`${Math.floor(x)},${Math.floor(z)}`); wipe(); if (i == null) return; $('#here').setAttribute('cx', x); $('#here').setAttribute('cy', z); $('#here').setAttribute('visibility', 'visible');
  const b = data.snr[state.band], d = b.street[i] - b.box[i]; street.label([x, street.height(x, z) + 1.5, z], `${b.street[i].toFixed(0)} dB`);
  say.textContent = `Buildings alone say ${b.box[i].toFixed(0)} dB here. The 3D street says ${b.street[i].toFixed(0)} dB, ${Math.abs(d).toFixed(0)} dB ${d < 0 ? 'weaker' : 'stronger'}. The antenna is ${Math.round(Math.hypot(x - 140.03, z + 6.95))} m away.`;
});
$('#look').onclick = () => { site.visible = true; $('#waves').setAttribute('aria-pressed', true); street.view([8, 5, 2.5], [38, 6, -1]); wipe(); };
$('#waves').onclick = e => { site.visible = !site.visible; e.target.setAttribute('aria-pressed', site.visible); wipe(); };
if (innerWidth < 600) $('details').open = false;
paint();

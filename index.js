// Paint simulated 6G signal on a real street, and compare it with the same street as plain boxes.
import { openModel } from 'https://openstreet3d.org/lib/model.js';

const $ = s => document.querySelector(s), say = $('output');
const data = await (await fetch('results/signal.json')).json();                  // SNR in dB for every square metre
const street = await openModel($('canvas'), { eye: [-62, 15, 3], look: [-36, 0, 0] }), { THREE, scene } = street;
const state = { show: 'difference', band: '12.7' };

const COLD = [[68, 1, 84], [59, 82, 139], [33, 145, 140], [94, 201, 98], [253, 231, 37]], DIFF = [[178, 24, 43], [239, 138, 98], [247, 247, 247], [103, 169, 207], [33, 102, 172]];
const blend = (ramp, t) => { t = Math.max(0, Math.min(.9999, t)) * (ramp.length - 1); const i = t | 0; return ramp[i].map((a, k) => (a + (ramp[i + 1][k] - a) * (t - i)) / 255); };
const value = i => { const b = data.snr[state.band]; return state.show === 'difference' ? b.street[i] - b.box[i] : b[state.show][i]; };

// One flat square per receiver, just above the ground.
const n = data.x.length, at = new Map(data.x.map((x, i) => [`${x},${data.z[i]}`, i])), pos = [], index = [], color = new Float32Array(n * 12);
for (let i = 0; i < n; i++) { for (const [a, b] of [[.03, .03], [.03, .97], [.97, .97], [.97, .03]]) { const x = data.x[i] + a, z = data.z[i] + b; pos.push(x, street.height(x, z) + .04, z); } const k = i * 4; index.push(k, k + 1, k + 2, k, k + 2, k + 3); }
const geo = new THREE.BufferGeometry(); geo.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); geo.setAttribute('color', new THREE.BufferAttribute(color, 3)); geo.setIndex(index);
const sheet = new THREE.Mesh(geo, new THREE.MeshBasicMaterial({ vertexColors: true, transparent: true, opacity: .8, depthWrite: false, toneMapped: false, side: THREE.DoubleSide, polygonOffset: true, polygonOffsetFactor: -4 })); sheet.renderOrder = 40; scene.add(sheet);

function paint() {
  const diff = state.show === 'difference', [lo, hi] = diff ? [-15, 15] : data.range[state.band], ramp = diff ? DIFF : COLD, c = new THREE.Color();
  for (let i = 0; i < n; i++) { c.setRGB(...blend(ramp, (value(i) - lo) / (hi - lo)), THREE.SRGBColorSpace); for (let k = 0; k < 4; k++) c.toArray(color, i * 12 + k * 3); }
  geo.attributes.color.needsUpdate = true; street.redraw();
  $('.key').style.background = `linear-gradient(90deg, ${ramp.map(q => `rgb(${q})`)})`; const [a, b] = document.querySelectorAll('.ends span');
  a.textContent = diff ? 'Weaker in the 3D street' : `${lo} dB`; b.textContent = diff ? 'Stronger' : `${hi} dB`;
  say.textContent = `On ${Math.round(data.over6[state.band])}% of the sidewalk the two differ by more than 6 dB. Click the street to compare a spot.`;
}
for (const [key, options] of [['show', [['box', 'Boxes'], ['street', '3D street'], ['difference', 'Difference']]], ['band', [['3.5', '3.5 GHz'], ['12.7', '12.7 GHz'], ['28', '28 GHz']]]]) {
  const row = $('.actions').appendChild(document.createElement('div'));
  for (const [v, text] of options) { const b = row.appendChild(document.createElement('button')); b.textContent = text; b.setAttribute('aria-pressed', state[key] === v); b.onclick = () => { state[key] = v; for (const o of row.children) o.setAttribute('aria-pressed', o === b); street.clear(); paint(); }; }
}
street.onClick((x, z) => {
  const i = at.get(`${Math.floor(x)},${Math.floor(z)}`); street.clear(); if (i == null) return;
  const b = data.snr[state.band], d = b.street[i] - b.box[i]; street.label([x, street.height(x, z) + 1.5, z], `${b.street[i].toFixed(0)} dB`);
  say.textContent = `Boxes say ${b.box[i].toFixed(0)} dB here. The 3D street says ${b.street[i].toFixed(0)} dB, ${Math.abs(d).toFixed(0)} dB ${d < 0 ? 'weaker' : 'stronger'}.`;
});
paint();

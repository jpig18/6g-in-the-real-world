"""Simulate a real cell site on both streets with NVIDIA's Sionna RT. Run: python src/simulate.py

Every setting is the same for both streets. The ones the paper does not state are listed in ASSUMPTIONS.md.
"""
import json, time
import numpy as np, drjit as dr, mitsuba as mi, sionna.rt as rt
from sionna.rt.radio_map_solvers import radio_map_solver as rms
from scene import BLOCK, BUILD, PLY, ROOT

C = 299792458.
BANDS = {"3.5": (3.5e9, 100e6, 1), "12.7": (12.7e9, 400e6, 4), "28": (28e9, 400e6, 8)}     # carrier, bandwidth, antennas per side
POWER_DBM, NOISE_FIGURE_DB, SEEDS, RAYS, SCATTER = 44., 9., (1, 2, 3, 4), 4_000_000, .3
STREET_HEADING = 335.4                                                                      # compass direction of +X

# Verizon at 49 Davis Square: chimneys on permit drawing C-1, antenna centres 7'-4" above the lower roof. (name, compass azimuth, x, z)
SECTORS = (("alpha", 60, 140.03, -6.95), ("beta", 160, 140.03, -6.95), ("gamma", 320, 173.57, -19.78))
HEIGHT, DOWNTILT = 14.85 + (65 + 2 / 12 - 57 - 10 / 12) * .3048, 12


def noise_dbm(band): return 10 * np.log10(1.380649e-23 * 290 * BANDS[band][1] * 1e3) + NOISE_FIGURE_DB
def leaf_loss(f): return .45 * (f / 1e9) ** .284                                            # Weissberger, dB per metre of foliage in leaf


class Crowns:
    """Tree crowns as ellipsoids that weaken a path by the distance it travels inside them."""
    def __init__(self, rows, db_per_m): self.rows, self.k = rows, db_per_m
    def amp(self, o, d, t):
        inside = dr.zeros(mi.Float, dr.width(o))
        for c in self.rows:
            k = mi.Vector3f(1 / c["r"], 1 / c["r"], 1 / c["h"]); q, e = (o - mi.Point3f(*c["c"])) * k, d * k
            a, b, g = dr.dot(e, e), dr.dot(q, e), dr.dot(q, q) - 1; D = b * b - a * g; r = dr.sqrt(dr.maximum(D, 0))
            inside += dr.select(D > 0, dr.maximum(dr.minimum((-b + r) / a, t) - dr.maximum((-b - r) / a, 0), 0), 0)
        return dr.power(10., -self.k * inside / 20)


class LeafyMap(rms.MeshRadioMap):
    crowns = None
    def add_paths(self, e, w, si, k, tx, active, diffracted_paths, *a, **kw):
        if self.crowns and not diffracted_paths:
            m = self.crowns.amp(si.p - si.t * k, k, dr.select(si.is_valid(), si.t, 0)); e = [x * m for x in e]
        return super().add_paths(e, w, si, k, tx, active, diffracted_paths, *a, **kw)


class Solver(rt.RadioMapSolver):
    """Sionna's radio map solver, with foliage loss on every straight piece of a path. Stock Sionna has no foliage model."""
    def __init__(self, crowns=None): super().__init__(); self.crowns = crowns
    def __call__(self, *a, **k):
        old = rms.MeshRadioMap; rms.MeshRadioMap = type("Map", (LeafyMap,), {"crowns": self.crowns})
        try: return super().__call__(*a, **k)
        finally: rms.MeshRadioMap = old
    def _sample_radio_material(self, si, k, e, *a):
        if self.crowns:
            t = dr.select(si.is_valid(), si.t, 0); m = self.crowns.amp(si.p - t * k, k, t); e = [x * m for x in e]
        return super()._sample_radio_material(si, k, e, *a)
    def _evaluate_radio_material_diffraction(self, shape, w, p, ki, ko, e, d, d1, active):
        out = super()._evaluate_radio_material_diffraction(shape, w, p, ki, ko, e, d, d1, active)
        if self.crowns: m = self.crowns.amp(p - d1 * ki, ki, d1) * self.crowns.amp(p, ko, dr.select(active, d, 0)); out = [x * m for x in out]
        return out


# ---- The block fills under 1% of the sky around an antenna, so a cone around it gets its own dense batch of rays.
def cone(pos):
    c = np.array([(x, y, z) for x in np.linspace(BLOCK[0] - 2, BLOCK[1] + 2, 20) for y in (-22, 0, 22) for z in (-1, 25)]) - pos
    a = np.arctan2(c[:, 1], c[:, 0]); m = np.arctan2(np.sin(a).mean(), np.cos(a).mean()); a = (a - m + np.pi) % (2 * np.pi) - np.pi
    e, k = np.arctan2(c[:, 2], np.hypot(c[:, 0], c[:, 1])), np.radians(3)
    return m + a.min() - k, m + a.max() + k, max(e.min() - k, -1.55), min(e.max() + k, 1.5)

class aim:
    """Send rays only into the cones ("in"), or everywhere else ("out")."""
    def __init__(self, part, cones): self.part, self.cones = part, cones
    def __enter__(self): self.old = rms.spawn_ray_from_sources; rms.spawn_ray_from_sources = self.spawn
    def __exit__(self, *a): rms.spawn_ray_from_sources = self.old
    def spawn(self, lattice, n, positions):
        k = dr.shape(positions)[1]; i, j = dr.repeat(dr.arange(mi.UInt, k), n), dr.tile(dr.arange(mi.UInt, n), k)
        a0, a1, e0, e1 = [dr.gather(mi.Float, mi.Float([c[q] for c in self.cones]), i) for q in range(4)]
        uv = lattice(n); u, v = dr.gather(mi.Float, uv.x, j), dr.gather(mi.Float, uv.y, j)
        z, a = (dr.lerp(dr.sin(e0), dr.sin(e1), u), dr.lerp(a0, a1, v)) if self.part == "in" else (1 - 2 * u, 2 * dr.pi * v)
        r = dr.sqrt(dr.maximum(1 - z * z, 0)); d = mi.Vector3f(r * dr.cos(a), r * dr.sin(a), z)
        if self.part == "out":
            b = a - .5 * (a0 + a1); b -= 2 * dr.pi * dr.round(b / (2 * dr.pi))
            d = dr.select((dr.abs(b) < .5 * (a1 - a0)) & (z > dr.sin(e0)) & (z < dr.sin(e1)), mi.Vector3f(0, 0, 1), d)
        return mi.Ray3f(dr.gather(mi.Point3f, positions, i), d)


# ---- Scenes
SHARED = ["ground_elm:concrete", "ground_ring:concrete", "box_ring:concrete"]
THICK = dict(concrete=.2, brick=.2, wood=.05, glass=.006, metal=.01)
def layers(kind):
    if kind == "box": return SHARED + ["box_elm:concrete"]
    parts = [p.stem for p in sorted(PLY.glob("*.ply")) if p.stem.startswith("fronts" if kind == "shapes" else ("fronts", "things", "trunks"))]
    return SHARED + [f"{p}:{'concrete' if kind == 'shapes' else p.split('_')[-1]}" for p in parts]
def load(kind, scatter=SCATTER):
    use = [l.split(":") for l in layers(kind)]
    mats = "".join(f'<bsdf type="itu-radio-material" id="{m}"><string name="type" value="{m}"/><float name="thickness" value="{THICK[m]}"/><float name="scattering_coefficient" value="{0. if m == "metal" else scatter}"/></bsdf>\n' for m in sorted({m for _, m in use}))
    shapes = "".join(f'<shape type="ply" id="mesh-{n}"><string name="filename" value="ply/{n}.ply"/><boolean name="face_normals" value="true"/><ref id="{m}" name="bsdf"/></shape>\n' for n, m in use)
    f = BUILD / f"{kind}.xml"; f.write_text(f'<scene version="2.1.0">\n{mats}{shapes}</scene>'); return rt.load_scene(str(f), merge_shapes=True)


def simulate(scene, band, trees, seeds=SEEDS):   # trees: False, "crowns" (measured) or "crowns_stock" (as drawn)
    """Path gain to every square: (seeds, beams, squares), linear."""
    f, _, side = BANDS[band]; scene.frequency = f
    scene.tx_array = array = rt.PlanarArray(num_rows=side, num_cols=side, vertical_spacing=.5, horizontal_spacing=.5, pattern="tr38901", polarization="V")
    scene.rx_array = rt.PlanarArray(num_rows=1, num_cols=1, pattern="iso", polarization="V")
    # Beta faces Elm Street and can turn its beam in 10 degree steps. One antenna cannot steer, so 3.5 GHz has one beam.
    beams = [(n, az, x, z, s) for n, az, x, z in SECTORS for s in (range(-30, 31, 10) if n == "beta" and side > 1 else (0,))]
    for n in list(scene.transmitters): scene.remove(n)
    for n, az, x, z, s in beams: scene.add(rt.Transmitter(f"{n}{s:+d}", position=mi.Point3f(x, -z, HEIGHT), orientation=mi.Point3f(float(np.radians(STREET_HEADING - az)), float(np.radians(DOWNTILT)), 0.), power_dbm=POWER_DBM))
    p = array.positions(C / f).numpy().reshape(3, -1).T; w = [np.exp(-2j * np.pi * (p @ [np.cos(np.radians(s)), -np.sin(np.radians(s)), 0]) * f / C) / side for *_, s in beams]
    w = mi.TensorXf(np.real(w).astype(np.float32)), mi.TensorXf(np.imag(w).astype(np.float32))
    cones = [cone([x, -z, HEIGHT]) for _, _, x, z, _ in beams]; share = np.array([(c[1] - c[0]) * (np.sin(c[3]) - np.sin(c[2])) / (4 * np.pi) for c in cones])[:, None]
    squares = mi.load_dict({"type": "ply", "filename": str(BUILD / "cells.ply"), "face_normals": True, "bsdf": {"type": "diffuse"}})
    solve = Solver(Crowns(json.loads((BUILD / f"{trees}.json").read_text()), leaf_loss(f)) if trees else None)
    def go(part, seed, bounce=True):
        with aim(part, cones):
            g = solve(scene, measurement_surface=squares, samples_per_tx=RAYS, seed=seed, precoding_vec=w, max_depth=5 if bounce else 1, los=bounce, specular_reflection=bounce,
                      diffuse_reflection=bounce, refraction=False, diffraction=not bounce, edge_diffraction=False).path_gain.numpy()
        return np.nan_to_num(g).reshape(len(beams), -1, 2).mean(-1)
    return np.array([go("in", s) * share + go("out", s + 100) + go("in", s + 200, bounce=False) for s in seeds])


def snr(gain, band): return POWER_DBM + 10 * np.log10(np.maximum(gain.mean(0).max(0), 1e-30)) - noise_dbm(band)


RUNS = {  # name: (scene, trees weaken the signal, seeds, scattering)
    "box": ("box", False, SEEDS, SCATTER), "street": ("street", "crowns", SEEDS, SCATTER),
    "box + trees": ("box", "crowns", SEEDS, SCATTER), "street, no trees": ("street", False, SEEDS, SCATTER), "building shapes only": ("shapes", False, SEEDS, SCATTER),
    "box, other rays": ("box", False, (11, 12, 13, 14), SCATTER), "street, other rays": ("street", "crowns", (11, 12, 13, 14), SCATTER),
    "box, no scattering": ("box", False, SEEDS, 0.), "street, no scattering": ("street", "crowns", SEEDS, 0.),
    "street, stock tree shapes": ("street", "crowns_stock", SEEDS, SCATTER)}

if __name__ == "__main__":
    out = {}
    for name, (kind, trees, seeds, scatter) in RUNS.items():
        scene = load(kind, scatter)
        for band in BANDS:
            t = time.time(); out[f"{name}@{band}"] = snr(simulate(scene, band, trees, seeds), band).astype(np.float32); print(f"{name} @ {band} GHz: median {np.median(out[f'{name}@{band}']):.1f} dB, {time.time() - t:.0f} s", flush=True)
        np.savez_compressed(ROOT / "results/snr.npz", **out)

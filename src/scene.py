"""Build the two streets that get compared.

  box      every building is its outline pulled up to one flat height, all concrete
  street   the open 3D model of Elm Street: storefronts, windows, signs, poles and trees, each with its material

Both share the ground, the surrounding blocks and the antennas. Run: python src/scene.py
Local frame: X along the street, Y to the left of it, Z up, in metres. OpenStreet3D uses x, y (up), z (right), so (X, Y, Z) = (x, -z, y).
"""
import gzip, io, json, urllib.request
from pathlib import Path
import numpy as np, shapely, trimesh
from PIL import Image
from shapely import contains_xy
from shapely.geometry import Polygon, box

ROOT = Path(__file__).parents[1]
BUILD, PLY, DATA = ROOT / "build", ROOT / "build/ply", ROOT / "data"
MODEL = "https://openstreet3d.org/v1/models/elm-street/"
BLOCK = (-88, 44)          # the 132 m of Elm Street that is modelled in detail
LIFT = 0.07                # the model's ground against federal LiDAR, median over the block

# What each surface in the model is made of, as an ITU radio material. Fabric lets radio through, so it is left out.
ITU = dict(brick="brick", brickw="brick", brickr="brick", siding="wood", planks="wood", fabric=None)   # anything else is concrete


def fetch(name):
    f = BUILD / "model" / name
    if not f.exists():
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(urllib.request.urlopen(urllib.request.Request(MODEL + name, headers={"User-Agent": "python"})).read())
    return f.read_bytes()


def reader(name):
    index, raw = json.loads(fetch(f"{name}.json")), gzip.decompress(fetch(f"{name}.bin.gz"))
    def get(part, key):
        start, count, kind, scale = index[part][key]
        a = np.frombuffer(raw, kind, count, start)
        return a.astype(int) if key == "index" else a.astype(float) * (scale or 1)
    return get


def local(p, lift=LIFT):
    return np.stack([p[..., 0], -p[..., 2], p[..., 1] + lift], -1)


def save(name, tri):
    """Triangles (n, 3, 3) to a PLY file."""
    tri = np.asarray(tri, float).reshape(-1, 3, 3)
    m = trimesh.Trimesh(tri.reshape(-1, 3), np.arange(len(tri) * 3).reshape(-1, 3), process=False)
    m.merge_vertices(digits_vertex=3)
    m.update_faces(m.nondegenerate_faces(height=1e-4)); m.update_faces(m.unique_faces()); m.remove_unreferenced_vertices()
    if len(m.faces): m.export(PLY / f"{name}.ply", vertex_normal=False)
    return len(m.faces)


def boxes(rows):
    out = []
    for r in rows:
        shape = Polygon(r["ring"], r["holes"]).buffer(0).simplify(0.05)
        for q in getattr(shape, "geoms", [shape]):
            if q.geom_type != "Polygon" or q.area < 4 or r["top"] - r["foot"] < 1.5: continue
            m = trimesh.creation.extrude_polygon(q, r["top"] - r["foot"] + 1, engine="earcut"); m.apply_translation([0, 0, r["foot"] - 1])
            out.append(m.triangles)
    return np.concatenate(out)


def crowns(stock=False):
    """Tree crowns as ellipsoids. Position and height come from the model, crown base and radius from federal aerial LiDAR.

    The model draws stock tree shapes whose leaves start about 1.5 m up. The LiDAR says 2 to 5 m, and that matters a lot for radio.
    ``stock`` gives the drawn shapes instead, to show how much.
    """
    out = []
    if not stock:
        for i, t in enumerate(json.loads((DATA / "trees.json").read_text())):
            out.append(dict(id=f"tree{i}", x=t["x"], z=t["z"], c=[t["x"], -t["z"], (t["crown_base"] + t["height"]) / 2 + LIFT], r=t["crown_radius"], h=(t["height"] - t["crown_base"]) / 2))
        return out
    get = reader("models"); shape = {k: get(f"tree{k}_leaf", "position").reshape(-1, 3) for k in range(4)}
    for i, (x, z, h, k) in enumerate(json.loads(fetch("place.json"))["trees"]):
        if not (BLOCK[0] - 4 < x < BLOCK[1] + 6 and abs(z) < 12): continue
        leaf = shape[k] * [h * .84, h, h * .84]; leaf = leaf[leaf[:, 1] > 2.6]; mid, half = leaf.mean(0), np.sqrt(5) * leaf.std(0)
        out.append(dict(id=f"tree{i}", x=x, z=z, c=local(mid + [x, 0, z]).tolist(), r=float((half[0] + half[2]) / 2), h=float(half[1])))
    return out


def main():
    PLY.mkdir(parents=True, exist_ok=True); [f.unlink() for f in PLY.glob("*.ply")]
    rows = json.loads((DATA / "buildings.json").read_text()); n = {}
    elm = [r for r in rows if r["elm"]]
    n["box_ring"] = save("box_ring", boxes([r for r in rows if not r["elm"]])); n["box_elm"] = save("box_elm", boxes(elm))

    # Ground: the model on the block, federal LiDAR around it (kept just under the model where they meet).
    get = reader("street"); tri = lambda part: get(part, "position").reshape(-1, 3)[get(part, "index").reshape(-1, 3)]
    n["ground_elm"] = save("ground_elm", local(tri("ground")))
    g = np.load(DATA / "ground.npz"); X, Y = np.meshgrid(g["x"], g["y"], indexing="ij"); Z = g["z"] / 100.
    Z = np.where((X > -91.5) & (X < 47.5) & (abs(Y) < 13.5), np.minimum(Z, -.2) - .3, Z)
    v = np.stack([X, Y, Z], -1); a, b, c, d = v[:-1, :-1], v[1:, :-1], v[1:, 1:], v[:-1, 1:]
    n["ground_ring"] = save("ground_ring", np.concatenate([np.stack([a, b, c], -2).reshape(-1, 3, 3), np.stack([a, c, d], -2).reshape(-1, 3, 3)]))

    # The street. The second number of "lay" says what a surface belongs to: 0 is a thing on the street or a trim, the rest are fronts.
    place = json.loads(fetch("place.json")); names = {v: k for k, v in place["lay"].items()}
    wall, lay = tri("wall"), get("wall", "lay").reshape(-1, 2)[get("wall", "index").reshape(-1, 3)[:, 0]].astype(int)
    mid = wall.mean(1); loose = (lay[:, 1] == 0) & (abs(mid[:, 2]) < 7.6)
    groups = {}
    for i, name in names.items():
        for part, m in (("things", (lay[:, 0] == i) & loose), ("fronts", (lay[:, 0] == i) & ~loose)):
            kind = ITU.get(name, "concrete")
            if name == "plaster" and part == "things": kind = "metal"               # painted posts, hydrants, meters and boxes
            if kind and m.any(): groups.setdefault(f"{part}_{kind}", []).append(wall[m])
    groups["fronts_glass"], groups["fronts_metal"], groups["things_signs_metal"] = [tri("glass")], [tri("mull")], [tri("sign")]
    # Sides, backs and roofs, only for buildings that face the block. Further out the model's heights are approximate, so both versions keep boxes there.
    far = tri("far"); at = far.mean(1); own = shapely.unary_union([Polygon(r["ring"]).buffer(1) for r in elm])
    groups["fronts_backs_concrete"] = [far[contains_xy(own, at[:, 0], -at[:, 2]) & (far[..., 1].max(1) > .5)]]
    for k, v in groups.items(): n[k] = save(k, local(np.concatenate(v)))
    trees = crowns(); trunk = []
    for t in trees:
        base = t["c"][2] - t["h"]; m = trimesh.creation.cylinder(.16, base + 1, sections=10); m.apply_translation([t["x"], -t["z"], base / 2 + .3]); trunk.append(m.triangles)
    n["trunks_wood"] = save("trunks_wood", np.concatenate(trunk)); (BUILD / "crowns.json").write_text(json.dumps(trees)); (BUILD / "crowns_stock.json").write_text(json.dumps(crowns(stock=True)))

    # Receivers: 1 m squares, 1.5 m above the ground, wherever a person could stand in both versions.
    walk = np.asarray(Image.open(io.BytesIO(fetch("walk.png"))).convert("RGBA")).astype(float)
    def height(x, z): return walk[np.clip(((z + 16) / .1).astype(int), 0, walk.shape[0] - 1), np.clip(((x + 156) / .1).astype(int), 0, walk.shape[1] - 1), 1] * .002 - .4
    solid = np.concatenate([wall[lay[:, 1] > 0], tri("glass")]).reshape(-1, 3); solid = solid[abs(solid[:, 2]) > 7]
    def front(x, side):
        q = abs(solid[(np.sign(solid[:, 2]) == side) & (abs(solid[:, 0] - x) < 2), 2]); return np.percentile(q, 20) - .3 if len(q) > 5 else 8.8
    un = shapely.unary_union([Polygon(r["ring"], r["holes"]).buffer(0) for r in rows]); cells = []
    for x in range(*BLOCK):
        l, r = front(x + .5, -1), front(x + .5, 1)
        for z in range(-12, 12):
            if z < -l or z + 1 > r or un.intersects(box(x, -z - 1, x + 1, -z)): continue
            cells.append((x, z, float(height(np.array(x + .5), np.array(z + .5)))))
    cells = np.array(cells); x, z, y = cells.T; up = y + LIFT + 1.5
    sq = np.stack([np.stack([x + a, -(z + b), up], -1) for a, b in ((0, 0), (0, 1), (1, 1), (1, 0))], 1); f = np.arange(len(cells))[:, None] * 4
    trimesh.Trimesh(sq.reshape(-1, 3), np.stack([f + [0, 1, 2], f + [0, 2, 3]], 1).reshape(-1, 3), process=False).export(BUILD / "cells.ply", vertex_normal=False)   # triangles 2k and 2k+1 are square k
    np.savez(BUILD / "cells.npz", x=x.astype(int), z=z.astype(int), sidewalk=y > -.035)
    n.update(squares=len(cells), sidewalk=int((y > -.035).sum()), trees=len(trees), buildings=len(rows), elm_buildings=len(elm))
    (BUILD / "counts.json").write_text(json.dumps(n, indent=1)); print(json.dumps(n, indent=1))


if __name__ == "__main__": main()

"""Genera las instancias .json (N = 10, 15, 20, 25 destinos, >=3 polígonos no-fly).

Uso: python scripts/generate_instances.py [--out instances]
Semilla fija por tamaño -> dataset reproducible. Cada instancia se acepta sólo si el
algoritmo geométrico encuentra al menos una ruta factible (existe circuito hamiltoniano).
"""
from __future__ import annotations
import argparse, json, math, os, random, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from common.geometry import point_in_polygon, dist_point_segment
from common.instance import Instance
from geo_heuristic.geo import solve as geo_solve

SIZE = 100.0


def rand_polygon(rng, cx, cy, rad):
    k = rng.choice([4, 5, 6])
    off = rng.uniform(0, 2 * math.pi)
    step = 2 * math.pi / k
    # vértices sobre un círculo con ángulos repartidos + jitter -> polígono convexo y no degenerado
    angs = [off + i * step + rng.uniform(-0.3, 0.3) * step for i in range(k)]
    return [(round(cx + rad * math.cos(a), 2), round(cy + rad * math.sin(a), 2)) for a in angs]


def min_dist_poly(p, poly):
    return min(dist_point_segment(p, poly[i], poly[(i + 1) % len(poly)]) for i in range(len(poly)))


def build(N: int, seed: int, n_poly: int = 4, n_st: int = 3, n_risk: int = 3):
    rng = random.Random(seed)
    hub = (SIZE / 2, SIZE / 2)
    polys = []
    while len(polys) < n_poly:
        cx, cy = rng.uniform(15, 85), rng.uniform(15, 85)
        rad = rng.uniform(8, 12)
        if math.dist((cx, cy), hub) < rad + 12:
            continue
        if any(math.dist((cx, cy), (sum(p[0] for p in q) / len(q), sum(p[1] for p in q) / len(q))) < 26 for q in polys):
            continue
        polys.append(rand_polygon(rng, cx, cy, rad))

    def free_point():
        while True:
            p = (round(rng.uniform(4, SIZE - 4), 2), round(rng.uniform(4, SIZE - 4), 2))
            if all(not point_in_polygon(p, q) and min_dist_poly(p, q) > 2.5 for q in polys):
                return p

    dests = []
    while len(dests) < N:
        p = free_point()
        if all(math.dist(p, q) > 6 for q in dests + [hub]):
            dests.append(p)
    stations = []
    while len(stations) < n_st:
        p = free_point()
        if all(math.dist(p, q) > 25 for q in stations):
            stations.append(p)
    risk_zones = [{"x": round(rng.uniform(15, 85), 2), "y": round(rng.uniform(15, 85), 2),
                   "radius": round(rng.uniform(12, 20), 2), "weight": round(rng.uniform(0.5, 2.0), 2)}
                  for _ in range(n_risk)]
    return {
        "name": f"drones_N{N}", "seed": seed, "capacity": 260.0,
        "hub": list(hub), "destinations": [list(p) for p in dests], "stations": [list(p) for p in stations],
        "polygons": [[list(v) for v in q] for q in polys],
        "risk_zones": risk_zones, "wind": [1.0, 0.4],
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="instances")
    ap.add_argument("--sizes", type=int, nargs="+", default=[10, 15, 20, 25])
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    for N in args.sizes:
        seed = 1000 + N
        while True:
            data = build(N, seed)
            inst = Instance(data)
            arch = geo_solve(inst)
            if arch.items:
                break
            seed += 1
        data["seed"] = seed
        path = os.path.join(args.out, f"drones_N{N}.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=1)
        print(f"{path}: seed={seed}, arcos visibles={sum(map(sum, inst.arc))}/{inst.V*(inst.V-1)}, "
              f"frente geo={len(arch.items)} soluciones")


if __name__ == "__main__":
    main()

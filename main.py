"""Punto de entrada único.

    python main.py                          # todas las instancias de instances/*.json
    python main.py instances/drones_N15.json --reps 5 --bb-time 10

Para cada instancia y algoritmo: 5 réplicas de tiempo (semillas 0..4), 1 ejecución extra
con tracemalloc para memoria pico, frente de Pareto (dist, riesgo, recargas), hipervolumen
normalizado y diversidad. Escribe results/results.json, results/summary.csv y las gráficas.
"""
from __future__ import annotations
import argparse, csv, glob, json, os, statistics as st, sys, time, tracemalloc

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common.instance import load_instance
from common.metrics import hypervolume, diversity
import exact_bb.bb as bbmod
import geo_heuristic.geo as geomod
import metaheuristic.sa as samod

ALGOS = {
    "B&B": lambda inst, seed, a: bbmod.solve(inst, seed, time_limit=a.bb_time, return_solver=True),
    "Geométrico": lambda inst, seed, a: (geomod.solve(inst, seed), None),
    "Rec. simulado": lambda inst, seed, a: (samod.solve(inst, seed), None),
}


def nondominated(points):
    from common.instance import dominates
    pts = sorted(set(points))
    return [p for p in pts if not any(dominates(q, p) for q in pts)]


def run_instance(path, args):
    inst = load_instance(path)
    rec = {"instance": inst.name, "N": inst.N, "algos": {}}
    for name, fn in ALGOS.items():
        times, fronts, orders, extra = [], [], [], []
        for rep in range(args.reps):
            t0 = time.perf_counter()
            arch, solver = fn(inst, rep, args)
            times.append(time.perf_counter() - t0)
            fronts.append(arch.front())
            orders.append({str(k): v for k, v in arch.items.items()})
            if solver is not None:
                extra.append({"nodes": solver.nodes, "timed_out": solver.timed_out})
        tracemalloc.start()
        fn(inst, 0, args)
        peak = tracemalloc.get_traced_memory()[1]
        tracemalloc.stop()
        rec["algos"][name] = {"times": times, "peak_kib": peak / 1024, "fronts": fronts,
                              "orders": orders[0], "bb": extra}
        print(f"  {inst.name:12s} {name:14s} t={st.mean(times):7.3f}s  mem={peak/1024:8.1f} KiB  "
              f"|F|={[len(f) for f in fronts]}", flush=True)
    # normalización común por instancia
    allp = [p for a in rec["algos"].values() for f in a["fronts"] for p in f]
    rec["ideal"] = [min(p[i] for p in allp) for i in range(3)]
    rec["ref"] = [max(p[0] for p in allp) * 1.1, max(p[1] for p in allp) * 1.1, max(p[2] for p in allp) + 1]
    for name, a in rec["algos"].items():
        a["hv"] = [hypervolume(f, rec["ideal"], rec["ref"]) for f in a["fronts"]]
        a["div"] = [diversity(f, rec["ideal"], rec["ref"]) for f in a["fronts"]]
        a["size"] = [len(f) for f in a["fronts"]]
    return rec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("instances", nargs="*", default=sorted(glob.glob("instances/*.json"),
                    key=lambda p: int(''.join(c for c in os.path.basename(p) if c.isdigit()))))
    ap.add_argument("--reps", type=int, default=5)
    ap.add_argument("--bb-time", type=float, default=10.0, help="límite de tiempo del B&B (s)")
    ap.add_argument("--out", default="results")
    ap.add_argument("--no-plots", action="store_true")
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    results = []
    for p in args.instances:
        print(f"Instancia {p}", flush=True)
        results.append(run_instance(p, args))
    with open(os.path.join(args.out, "results.json"), "w", encoding="utf-8") as f:
        json.dump(results, f, indent=1)
    with open(os.path.join(args.out, "summary.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["instancia", "N", "algoritmo", "tiempo_medio_s", "tiempo_std_s", "memoria_pico_KiB",
                    "hv_medio", "hv_std", "diversidad_media", "tam_frente_medio"])
        for r in results:
            for name, a in r["algos"].items():
                sd = lambda x: st.pstdev(x) if len(x) > 1 else 0.0
                w.writerow([r["instance"], r["N"], name, f"{st.mean(a['times']):.4f}", f"{sd(a['times']):.4f}",
                            f"{a['peak_kib']:.1f}", f"{st.mean(a['hv']):.4f}", f"{sd(a['hv']):.4f}",
                            f"{st.mean(a['div']):.4f}", f"{st.mean(a['size']):.1f}"])
    if not args.no_plots:
        from scripts.make_plots import make_all
        make_all(results, args.instances, args.out)
    print("Resultados en", args.out)


if __name__ == "__main__":
    main()

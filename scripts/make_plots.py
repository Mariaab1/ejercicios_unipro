"""Gráficas: tiempo vs N (log), hipervolumen, diversidad, frentes de Pareto y rutas."""
from __future__ import annotations
import os, statistics as st
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon as MplPolygon

COL = {"B&B": "#1f77b4", "Geométrico": "#2ca02c", "Rec. simulado": "#d62728"}
MK = {"B&B": "o", "Geométrico": "s", "Rec. simulado": "^"}
plt.rcParams.update({"font.size": 10, "axes.grid": True, "grid.alpha": 0.3, "figure.dpi": 150})


def _sd(x):
    return st.pstdev(x) if len(x) > 1 else 0.0


def _line(results, key, ylabel, fname, out, log=False, fn=None):
    fig, ax = plt.subplots(figsize=(5.2, 3.4))
    Ns = [r["N"] for r in results]
    for name in COL:
        vals = [[(fn(x) if fn else x) for x in r["algos"][name][key]] for r in results]
        m = [st.mean(v) for v in vals]
        s = [_sd(v) for v in vals]
        ax.errorbar(Ns, m, yerr=s, label=name, color=COL[name], marker=MK[name], capsize=3, lw=1.6)
    ax.set_xlabel("Número de destinos N"); ax.set_ylabel(ylabel); ax.set_xticks(Ns)
    if log:
        ax.set_yscale("log")
    ax.legend(); fig.tight_layout(); fig.savefig(os.path.join(out, fname)); plt.close(fig)


def _bars(results, key, ylabel, fname, out):
    import numpy as np
    fig, ax = plt.subplots(figsize=(5.2, 3.4))
    Ns = [r["N"] for r in results]
    x = np.arange(len(Ns)); w = 0.26
    for i, name in enumerate(COL):
        m = [st.mean(r["algos"][name][key]) for r in results]
        s = [_sd(r["algos"][name][key]) for r in results]
        ax.bar(x + (i - 1) * w, m, w, yerr=s, label=name, color=COL[name], capsize=2)
    ax.set_xticks(x); ax.set_xticklabels([f"N={n}" for n in Ns]); ax.set_ylabel(ylabel)
    ax.legend(fontsize=8); fig.tight_layout(); fig.savefig(os.path.join(out, fname)); plt.close(fig)


def _combined(results, out):
    """Figura de 3 paneles para la memoria: tiempo (log), hipervolumen y diversidad."""
    import numpy as np
    with plt.rc_context({"font.size": 7.5}):
        fig, axes = plt.subplots(1, 3, figsize=(7.0, 2.5))
        Ns = [r["N"] for r in results]
        for name in COL:
            vals = [r["algos"][name]["times"] for r in results]
            axes[0].errorbar(Ns, [st.mean(v) for v in vals], yerr=[_sd(v) for v in vals], label=name,
                             color=COL[name], marker=MK[name], capsize=2, lw=1.4, ms=4)
        axes[0].set_yscale("log"); axes[0].set_ylabel("Tiempo medio (s, log)"); axes[0].set_xticks(Ns)
        axes[0].set_xlabel("N destinos"); axes[0].set_title("(a) Tiempo vs. N", fontsize=8)
        x = np.arange(len(Ns)); w = 0.26
        for ax, key, lab, ttl in ((axes[1], "hv", "Hipervolumen norm.", "(b) Hipervolumen"),
                                  (axes[2], "div", "Dist. media entre soluciones", "(c) Diversidad")):
            for i, name in enumerate(COL):
                ax.bar(x + (i - 1) * w, [st.mean(r["algos"][name][key]) for r in results], w,
                       yerr=[_sd(r["algos"][name][key]) for r in results], color=COL[name], capsize=1.5,
                       label=name)
            ax.set_xticks(x); ax.set_xticklabels([f"{n}" for n in Ns]); ax.set_xlabel("N destinos")
            ax.set_ylabel(lab); ax.set_title(ttl, fontsize=8)
        axes[0].legend(fontsize=6.5)
        fig.tight_layout(); fig.savefig(os.path.join(out, "metrics_combined.png"), dpi=200); plt.close(fig)


def _pareto(results, out):
    from scripts.experiments_util import union_front
    fig, axes = plt.subplots(2, 2, figsize=(7.0, 4.4))
    for ax, r in zip(axes.flat, results):
        for name in COL:
            pts = union_front(r["algos"][name]["fronts"])
            ax.scatter([p[0] for p in pts], [p[1] for p in pts], marker=MK[name], s=28 + 22 * 0,
                       c=[COL[name]] * len(pts), edgecolors="k", linewidths=0.4, label=name, alpha=0.85)
            for p in pts:
                ax.annotate(str(p[2]), (p[0], p[1]), fontsize=6, xytext=(3, 3), textcoords="offset points")
        ax.set_title(f"N={r['N']}", fontsize=9)
        ax.set_xlabel("Distancia"); ax.set_ylabel("Riesgo")
    axes[0, 0].legend(fontsize=7)
    fig.suptitle("Frentes de Pareto (la etiqueta de cada punto = nº de recargas)", fontsize=9)
    fig.tight_layout(); fig.savefig(os.path.join(out, "pareto_fronts.png")); plt.close(fig)


def _routes(results, paths, out, N=20):
    import json
    from common.instance import load_instance
    idx = [i for i, r in enumerate(results) if r["N"] == N][0]
    inst = load_instance(paths[idx])
    r = results[idx]
    fig, axes = plt.subplots(1, 3, figsize=(10, 3.6))
    for ax, name in zip(axes, COL):
        for poly in inst.polygons:
            ax.add_patch(MplPolygon(poly, closed=True, color="#999", alpha=0.7))
        for z in inst.risk_zones:
            ax.add_patch(plt.Circle((z["x"], z["y"]), z["radius"], color="orange", alpha=0.10))
        orders = r["algos"][name]["orders"]
        key = min(orders, key=lambda k: eval(k)[0])  # solución de menor distancia
        route = inst.route_nodes(orders[key])
        xs = [inst.coords[v][0] for v in route]; ys = [inst.coords[v][1] for v in route]
        ax.plot(xs, ys, "-", color=COL[name], lw=1.3)
        ax.scatter(*zip(*[inst.coords[v] for v in inst.dests]), c="k", s=12, zorder=3)
        ax.scatter(*zip(*[inst.coords[v] for v in inst.stations]), c="gold", marker="*", s=90, edgecolors="k", zorder=3)
        ax.scatter(*inst.coords[0], c="red", marker="D", s=50, zorder=4)
        ax.set_title(f"{name}  (d={eval(key)[0]:.0f}, r={eval(key)[1]:.0f}, rec={eval(key)[2]})", fontsize=8)
        ax.set_xlim(0, 100); ax.set_ylim(0, 100); ax.set_aspect("equal"); ax.grid(False)
        ax.set_xticks([]); ax.set_yticks([])
    fig.tight_layout(); fig.savefig(os.path.join(out, f"routes_N{N}.png")); plt.close(fig)


def make_all(results, paths, out):
    import sys
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    _line(results, "times", "Tiempo medio (s, escala log)", "time_vs_N.png", out, log=True)
    _bars(results, "hv", "Hipervolumen normalizado", "hypervolume.png", out)
    _bars(results, "div", "Diversidad (dist. media entre soluciones)", "diversity.png", out)
    _combined(results, out)
    _pareto(results, out)
    if any(r["N"] == 20 for r in results):
        _routes(results, paths, out, 20)

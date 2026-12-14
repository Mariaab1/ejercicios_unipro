"""Algoritmo geométrico (determinista) basado en visibilidad e intersección de segmentos.

Pipeline por cada vector de pesos lambda=(wd, wr, wc) de una malla del símplex:
  1. Ciclo inicial = envolvente convexa (Andrew) de hub+destinos si todas sus aristas son
     visibles (no cruzan polígonos no-fly); si no, ciclo mínimo hub-destino visible.
  2. Inserción más barata de los destinos restantes; sólo se consideran posiciones
     cuyos dos arcos nuevos superan el test de visibilidad.
  3. Mejora local 2-opt y reubicación (or-opt) manteniendo la visibilidad de los arcos.
  4. Evaluación real (dist, riesgo, recargas) con la regla de recarga del modelo.
La unión de las rutas resultantes se filtra a su frente de Pareto.
"""
from __future__ import annotations
import itertools
from common.instance import Instance, ParetoArchive
from common.geometry import convex_hull


def weight_grid(step: int = 4):
    """Malla del símplex {(a,b,c)/step : a+b+c=step}."""
    out = []
    for a in range(step + 1):
        for b in range(step + 1 - a):
            out.append((a / step, b / step, (step - a - b) / step))
    return out


class GeoSolver:
    def __init__(self, inst: Instance, grid_step: int = 4):
        self.inst = inst
        self.grid = weight_grid(grid_step)
        arcs = [(u, v) for u in range(inst.V) for v in range(inst.V) if inst.arc[u][v]]
        self.md = sum(inst.d[u][v] for u, v in arcs) / len(arcs)
        self.mr = (sum(inst.r[u][v] for u, v in arcs) / len(arcs)) or 1.0
        self.mc = sum(inst.c[u][v] for u, v in arcs) / len(arcs)

    # costes escalarizados -------------------------------------------------
    def _arc(self, w, u, v):
        i = self.inst
        if not i.arc[u][v]:
            return None
        return w[0] * i.d[u][v] / self.md + w[1] * i.r[u][v] / self.mr + w[2] * i.c[u][v] / self.mc

    def _tour_cost(self, w, cyc):
        tot = 0.0
        for k in range(len(cyc)):
            a = self._arc(w, cyc[k], cyc[(k + 1) % len(cyc)])
            if a is None:
                return None
            tot += a
        return tot

    # construcción -----------------------------------------------------------
    def _initial_cycle(self, w):
        inst = self.inst
        pts = [inst.coords[i] for i in range(inst.N + 1)]
        hull = convex_hull(pts)
        if all(inst.arc[hull[k]][hull[(k + 1) % len(hull)]] for k in range(len(hull))) and len(hull) >= 3:
            cyc = hull
            if 0 not in cyc:  # hub interior: se inserta en la posición más barata
                best = None
                for k in range(len(cyc)):
                    a, b = cyc[k], cyc[(k + 1) % len(cyc)]
                    x, y = self._arc(w, a, 0), self._arc(w, 0, b)
                    if x is None or y is None:
                        continue
                    cost = x + y - self._arc(w, a, b)
                    if best is None or cost < best[0]:
                        best = (cost, k)
                if best is None:
                    return None
                cyc = cyc[:best[1] + 1] + [0] + cyc[best[1] + 1:]
        else:
            cand = [v for v in inst.dests if inst.arc[0][v] and inst.arc[v][0]]
            if not cand:
                return None
            cyc = [0, max(cand, key=lambda v: inst.d[0][v])]
        i0 = cyc.index(0)
        return cyc[i0:] + cyc[:i0]

    def _insert_rest(self, w, cyc):
        rest = [v for v in self.inst.dests if v not in cyc]
        while rest:
            best = None
            for v in rest:
                for k in range(len(cyc)):
                    a, b = cyc[k], cyc[(k + 1) % len(cyc)]
                    x, y, z = self._arc(w, a, v), self._arc(w, v, b), self._arc(w, a, b)
                    if x is None or y is None:
                        continue  # arcos nuevos cruzan no-fly
                    cost = x + y - (z if z is not None else 0.0)
                    if best is None or cost < best[0]:
                        best = (cost, v, k)
            if best is None:
                return None  # sin inserción visible
            _, v, k = best
            cyc.insert(k + 1, v)
            rest.remove(v)
        return cyc

    # mejora local -----------------------------------------------------------
    def _improve(self, w, cyc):
        cur = self._tour_cost(w, cyc)
        improved = True
        while improved:
            improved = False
            n = len(cyc)
            for i in range(1, n - 1):                       # 2-opt (el hub, pos 0, queda fijo)
                for j in range(i + 1, n):
                    cand = cyc[:i] + cyc[i:j + 1][::-1] + cyc[j + 1:]
                    c = self._tour_cost(w, cand)
                    if c is not None and c < cur - 1e-12:
                        cyc, cur, improved = cand, c, True
            for i in range(1, n):                           # or-opt (reubicar un nodo)
                for j in range(1, n):
                    if i == j:
                        continue
                    cand = cyc[:]
                    v = cand.pop(i)
                    cand.insert(j, v)
                    c = self._tour_cost(w, cand)
                    if c is not None and c < cur - 1e-12:
                        cyc, cur, improved = cand, c, True
        return cyc

    # API ----------------------------------------------------------------------
    def solve(self):
        inst = self.inst
        arch = ParetoArchive()
        for w in self.grid:
            cyc = self._initial_cycle(w)
            if cyc is None:
                continue
            cyc = self._insert_rest(w, cyc)
            if cyc is None:
                continue
            cyc = self._improve(w, cyc)
            order = cyc[1:]
            D, R, K, viol = inst.evaluate(order)
            if viol == 0:
                arch.add((D, R, K), order)
        return arch


def solve(inst: Instance, seed: int = 0, **kw):
    """Interfaz común: devuelve ParetoArchive. (seed ignorado: algoritmo determinista)."""
    return GeoSolver(inst, **kw).solve()

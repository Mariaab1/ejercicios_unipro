"""Backtracking / Branch-and-Bound multiobjetivo con poda por cotas.

Se explora el árbol de permutaciones de destinos (hub fijo al inicio y al final) con la
regla de recarga del modelo aplicada incrementalmente. Para cada nodo parcial se calcula
un vector de cotas inferiores (dist, riesgo, recargas):
  * dist/riesgo: coste acumulado + suma, para cada nodo aún por visitar y para el hub,
    del mínimo arco entrante válido (cota de asignación relajada).
  * recargas: max(recargas actuales, ceil(consumo mínimo total / Q) - 1).
Se poda si el archivo de Pareto ya contiene una solución que domina débilmente la cota.
Es un algoritmo 'anytime': con límite de tiempo devuelve el mejor frente encontrado
(exacto si termina antes del límite). Ramas ordenadas por vecino más cercano.
"""
from __future__ import annotations
import math
import time
from common.instance import Instance, ParetoArchive, INF


class BBSolver:
    def __init__(self, inst: Instance, time_limit: float = 10.0):
        self.inst = inst
        self.time_limit = time_limit
        self.nodes = 0
        self.timed_out = False
        V = inst.V
        # mínimo arco entrante a cada destino/hub desde CUALQUIER nodo (incluidas estaciones):
        # así la cota también es válida cuando el tramo se realiza vía estación de recarga
        targets = inst.dests + [0]
        self.min_in_d = {}
        self.min_in_r = {}
        self.min_in_c = {}
        for v in targets:
            srcs = [u for u in range(V) if u != v and inst.arc[u][v]]
            self.min_in_d[v] = min(inst.d[u][v] for u in srcs)
            self.min_in_r[v] = min(inst.r[u][v] for u in srcs)
            self.min_in_c[v] = min(inst.c[u][v] for u in srcs)

    def solve(self) -> ParetoArchive:
        inst = self.inst
        self.arch = ParetoArchive()
        self.t0 = time.perf_counter()
        remaining = set(inst.dests)
        # cotas de lo que falta: sumas sobre (remaining ∪ {hub})
        self.sum_d = sum(self.min_in_d[v] for v in remaining) + self.min_in_d[0]
        self.sum_r = sum(self.min_in_r[v] for v in remaining) + self.min_in_r[0]
        self.sum_c = sum(self.min_in_c[v] for v in remaining) + self.min_in_c[0]
        self._dfs(0, inst.capacity, 0.0, 0.0, 0.0, 0, remaining, [])
        return self.arch

    def _dfs(self, u, bat, D, R, C, K, remaining, path):
        if self.timed_out:
            return
        self.nodes += 1
        if (self.nodes & 1023) == 0 and time.perf_counter() - self.t0 > self.time_limit:
            self.timed_out = True
            return
        inst = self.inst
        Q = inst.capacity
        if not remaining:  # cerrar en el hub
            dd, dr, k, _, vi = inst.step(u, 0, bat)
            if vi == 0:
                self.arch.add((D + dd, R + dr, K + k), path)
            return
        # candidatos ordenados por distancia (heurística de ramificación)
        # (un arco directo bloqueado puede salvarse vía estación: lo decide inst.step)
        cands = list(remaining)
        cands.sort(key=lambda v: inst.d[u][v] if inst.arc[u][v] else 1e6)
        for v in cands:
            dd, dr, k, nbat, vi = inst.step(u, v, bat)
            if vi:
                continue
            nD, nR, nK = D + dd, R + dr, K + k
            nC = C + ((bat - nbat) if k == 0 else self.min_in_c[v])  # consumo mínimo acumulado (cota inferior)
            # actualizar sumas de cotas restando la contribución de v
            self.sum_d -= self.min_in_d[v]; self.sum_r -= self.min_in_r[v]; self.sum_c -= self.min_in_c[v]
            lbD = nD + self.sum_d
            lbR = nR + self.sum_r
            lbK = max(nK, math.ceil((nC + self.sum_c) / Q - 1e-9) - 1)
            if not self.arch.weakly_dominated((lbD, lbR, lbK)):
                remaining.discard(v)
                path.append(v)
                self._dfs(v, nbat, nD, nR, nC, nK, remaining, path)
                path.pop()
                remaining.add(v)
            self.sum_d += self.min_in_d[v]; self.sum_r += self.min_in_r[v]; self.sum_c += self.min_in_c[v]
            if self.timed_out:
                return


def solve(inst: Instance, seed: int = 0, time_limit: float = 10.0, return_solver: bool = False):
    s = BBSolver(inst, time_limit)
    arch = s.solve()
    return (arch, s) if return_solver else arch

"""Metaheurística aleatorizada: recocido simulado (SA) multiobjetivo por escalarización.

Para cada vector de pesos lambda=(wd, wr, wk) de una malla del símplex se ejecuta un SA
sobre permutaciones de destinos. Movimientos: 2-opt (inversión), intercambio y reubicación.
Energía = wd*dist/ref_d + wr*riesgo/ref_r + wk*recargas/ref_k + M*violaciones
(las rutas infactibles se penalizan). Enfriamiento geométrico T <- alpha*T.
Todas las rutas factibles visitadas alimentan un archivo de Pareto común.
Semilla inicial: nearest-neighbour aleatorizado; semilla del generador = parámetro seed.
"""
from __future__ import annotations
import math
import random
from common.instance import Instance, ParetoArchive


def weight_grid(step: int = 3):
    out = []
    for a in range(step + 1):
        for b in range(step + 1 - a):
            out.append((a / step, b / step, (step - a - b) / step))
    return out


def solve(inst: Instance, seed: int = 0, iters_per_weight: int | None = None,
          grid_step: int = 3, alpha: float = 0.9993, penalty: float = 5.0):
    rng = random.Random(seed)
    N = inst.N
    iters = iters_per_weight or (5000 + 500 * N)
    arch = ParetoArchive()

    # escalas de referencia: ruta aleatoria
    base = list(inst.dests)
    rng.shuffle(base)
    D0, R0, K0, _ = inst.evaluate(base)
    ref_d = max(D0, 1.0)
    ref_r = max(R0, 1.0)
    ref_k = 3.0

    def energy(w, obj):
        D, R, K, vi = obj
        return w[0] * D / ref_d + w[1] * R / ref_r + w[2] * K / ref_k + penalty * vi

    def initial():
        cur, rem, order = 0, set(inst.dests), []
        while rem:
            cands = [v for v in rem if inst.arc[cur][v]] or list(rem)
            cands.sort(key=lambda v: inst.d[cur][v] if inst.arc[cur][v] else 1e9)
            v = cands[0] if rng.random() < 0.7 else rng.choice(cands[:3])
            order.append(v); rem.discard(v); cur = v
        return order

    for w in weight_grid(grid_step):
        order = initial()
        obj = inst.evaluate(order)
        e = energy(w, obj)
        T0 = 0.15 * max(e, 0.1)
        T = T0
        for _ in range(iters):
            cand = order[:]
            r = rng.random()
            i, j = sorted(rng.sample(range(N), 2))
            if r < 0.5:
                cand[i:j + 1] = cand[i:j + 1][::-1]
            elif r < 0.75:
                cand[i], cand[j] = cand[j], cand[i]
            else:
                v = cand.pop(i)
                cand.insert(j, v)
            cobj = inst.evaluate(cand)
            ce = energy(w, cobj)
            if ce <= e or rng.random() < math.exp((e - ce) / T):
                order, obj, e = cand, cobj, ce
                if obj[3] == 0:
                    arch.add(obj[:3], order)
            T = max(T * alpha, 1e-6)
    return arch

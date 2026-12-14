"""Modelo del problema: grafo dirigido ponderado con pesos vectoriales
w = <distancia, riesgo, consumo de batería>, evaluación de rutas y
utilidades multiobjetivo (dominancia, filtrado de Pareto)."""
from __future__ import annotations
import json
import math
from dataclasses import dataclass, field
from .geometry import visible, dist_point_segment

INF = float("inf")


class Instance:
    """Instancia cargada desde .json.

    Nodos: 0 = hub, 1..N = destinos, N+1..N+S = estaciones de recarga.
    Arco (u,v) existe si el segmento uv no toca ningún polígono no-fly.
    """

    def __init__(self, data: dict):
        self.name = data["name"]
        self.capacity = float(data["capacity"])
        self.polygons = [[tuple(p) for p in poly] for poly in data["polygons"]]
        self.risk_zones = data["risk_zones"]
        self.wind = tuple(data["wind"])
        hub = data["hub"]
        self.coords = [tuple(hub)] + [tuple(p) for p in data["destinations"]] + \
                      [tuple(p) for p in data["stations"]]
        self.N = len(data["destinations"])
        self.S = len(data["stations"])
        self.V = len(self.coords)
        self.dests = list(range(1, self.N + 1))
        self.stations = list(range(self.N + 1, self.N + self.S + 1))
        self._build()

    # ------------------------------------------------------------------ pesos
    def _risk(self, a, b, samples: int = 12) -> float:
        """Integral numérica (regla del punto medio) de la densidad de riesgo
        sobre el segmento ab. Densidad: sum_z w_z * max(0, 1 - d/radius_z)."""
        length = math.dist(a, b)
        if length == 0:
            return 0.0
        tot = 0.0
        for k in range(samples):
            t = (k + 0.5) / samples
            p = (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]))
            for z in self.risk_zones:
                d = math.hypot(p[0] - z["x"], p[1] - z["y"])
                if d < z["radius"]:
                    tot += z["weight"] * (1 - d / z["radius"])
        return tot * length / samples

    def _consumption(self, a, b, dist: float) -> float:
        """Consumo = distancia * (1 + 0.35 * cos(ángulo entre rumbo y viento)).
        Viento en contra encarece, a favor abarata -> grafo dirigido asimétrico."""
        if dist == 0:
            return 0.0
        ux, uy = (b[0] - a[0]) / dist, (b[1] - a[1]) / dist
        wn = math.hypot(*self.wind)
        cosang = (ux * self.wind[0] + uy * self.wind[1]) / wn if wn else 0.0
        # viento sopla en dirección 'wind'; ir contra él (cos<0) consume más
        return dist * (1 - 0.35 * cosang)

    def _build(self):
        V = self.V
        self.arc = [[False] * V for _ in range(V)]
        self.d = [[INF] * V for _ in range(V)]
        self.r = [[INF] * V for _ in range(V)]
        self.c = [[INF] * V for _ in range(V)]
        for u in range(V):
            for v in range(V):
                if u == v:
                    continue
                a, b = self.coords[u], self.coords[v]
                if not visible(a, b, self.polygons):
                    continue
                dist = math.dist(a, b)
                self.arc[u][v] = True
                self.d[u][v] = dist
                self.r[u][v] = self._risk(a, b)
                self.c[u][v] = self._consumption(a, b, dist)
        # reserva de batería necesaria al llegar a v: consumo mínimo hasta un punto de recarga
        refuel = [0] + self.stations
        self.reserve = [0.0] * V
        for v in range(V):
            if v == 0 or v in self.stations:
                continue
            cs = [self.c[v][p] for p in refuel if self.arc[v][p]]
            self.reserve[v] = min(cs) if cs else 0.0
        # estación más barata para ir u -> s -> v (ordenadas por desvío en distancia)
        self.via = {}
        for u in range(V):
            for v in range(V):
                if u == v:
                    continue
                opts = []
                for s in self.stations:
                    if s in (u, v) or not (self.arc[u][s] and self.arc[s][v]):
                        continue
                    opts.append((self.d[u][s] + self.d[s][v], s))
                opts.sort()
                self.via[(u, v)] = [s for _, s in opts]

    # --------------------------------------------------------------- evaluación
    def step(self, u: int, v: int, bat: float):
        """Mueve u->v con batería bat. Decide recargar (desvío por estación) con la
        regla perezosa: ir directo si tras llegar queda reserva suficiente.
        Devuelve (dd, dr, nrecargas, nueva_bat, violaciones)."""
        Q = self.capacity
        res = self.reserve[v]
        if self.arc[u][v] and bat - self.c[u][v] >= res:
            return self.d[u][v], self.r[u][v], 0, bat - self.c[u][v], 0
        for s in self.via[(u, v)]:
            if self.c[u][s] <= bat and self.c[s][v] <= Q - res:
                return (self.d[u][s] + self.d[s][v], self.r[u][s] + self.r[s][v],
                        1, Q - self.c[s][v], 0)
        # sin estación válida: ir directo aunque falte reserva (puede dejar en apuros)
        if self.arc[u][v] and bat >= self.c[u][v]:
            return self.d[u][v], self.r[u][v], 0, bat - self.c[u][v], 0
        return 0.0, 0.0, 0, bat, 1  # infactible (arco bloqueado / batería insuficiente)

    def evaluate(self, order: list[int]):
        """order = permutación de destinos (hub implícito al inicio y al final).
        Devuelve (dist, riesgo, recargas, violaciones)."""
        bat = self.capacity
        D = R = 0.0
        K = viol = 0
        prev = 0
        for v in order:
            dd, dr, k, bat, vi = self.step(prev, v, bat)
            D += dd; R += dr; K += k; viol += vi
            prev = v
        dd, dr, k, bat, vi = self.step(prev, 0, bat)
        D += dd; R += dr; K += k; viol += vi
        return D, R, K, viol

    def route_nodes(self, order: list[int]) -> list[int]:
        """Reconstruye la ruta completa (con estaciones intercaladas) para dibujarla."""
        bat = self.capacity
        out = [0]
        prev = 0
        for v in list(order) + [0]:
            res = self.reserve[v]
            Q = self.capacity
            if self.arc[prev][v] and bat - self.c[prev][v] >= res:
                bat -= self.c[prev][v]
            else:
                done = False
                for s in self.via[(prev, v)]:
                    if self.c[prev][s] <= bat and self.c[s][v] <= Q - res:
                        out.append(s); bat = Q - self.c[s][v]; done = True; break
                if not done and self.arc[prev][v]:
                    bat -= self.c[prev][v]
            out.append(v)
            prev = v
        return out


def load_instance(path: str) -> Instance:
    with open(path, encoding="utf-8") as f:
        return Instance(json.load(f))


# ---------------------------------------------------------------- Pareto utils
def dominates(a, b) -> bool:
    """a domina a b (minimización)."""
    return all(x <= y for x, y in zip(a, b)) and any(x < y for x, y in zip(a, b))


class ParetoArchive:
    """Archivo de soluciones no dominadas. items: {obj(tuple): order}."""

    def __init__(self):
        self.items: dict[tuple, list[int]] = {}

    def add(self, obj: tuple, order: list[int]) -> bool:
        obj = (round(obj[0], 6), round(obj[1], 6), int(obj[2]))
        for o in self.items:
            if o == obj or dominates(o, obj):
                return False
        for o in [o for o in self.items if dominates(obj, o)]:
            del self.items[o]
        self.items[obj] = list(order)
        return True

    def weakly_dominated(self, bound: tuple) -> bool:
        """Existe solución del archivo que domina débilmente la cota 'bound'
        (<= en todo). Si es así, ninguna completación de la rama puede aportar."""
        for o in self.items:
            if o[0] <= bound[0] and o[1] <= bound[1] and o[2] <= bound[2]:
                return True
        return False

    def front(self):
        return sorted(self.items.keys())

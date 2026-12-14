"""Indicadores de calidad de frentes de Pareto: hipervolumen (3D exacto) y diversidad."""
from __future__ import annotations
import math


def hv2d(points, ref):
    """Área dominada (minimización) por puntos 2D respecto a ref."""
    pts = sorted(p for p in points if p[0] < ref[0] and p[1] < ref[1])
    area, best_y = 0.0, ref[1]
    for x, y in pts:
        if y < best_y:
            area += (ref[0] - x) * (best_y - y)
            best_y = y
    return area


def hv3d(points, ref):
    """Hipervolumen exacto en 3D por rebanado sobre el tercer objetivo."""
    pts = sorted((p for p in points if all(p[i] < ref[i] for i in range(3))), key=lambda p: p[2])
    if not pts:
        return 0.0
    vol = 0.0
    for i, p in enumerate(pts):
        z_next = pts[i + 1][2] if i + 1 < len(pts) else ref[2]
        if z_next > p[2]:
            vol += hv2d([(q[0], q[1]) for q in pts[: i + 1]], ref[:2]) * (z_next - p[2])
    return vol


def normalise(points, ideal, ref):
    return [tuple((p[i] - ideal[i]) / (ref[i] - ideal[i]) for i in range(3)) for p in points]


def hypervolume(points, ideal, ref):
    """Hipervolumen normalizado en [0,1] (cubo unidad entre ideal y ref)."""
    return hv3d(normalise(points, ideal, ref), (1.0, 1.0, 1.0))


def diversity(points, ideal, ref):
    """Distancia euclídea media entre pares de soluciones (objetivos normalizados)."""
    P = normalise(points, ideal, ref)
    if len(P) < 2:
        return 0.0
    s, n = 0.0, 0
    for i in range(len(P)):
        for j in range(i + 1, len(P)):
            s += math.dist(P[i], P[j]); n += 1
    return s / n

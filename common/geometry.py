"""Primitivas geométricas (Tema 7): orientación, intersección de segmentos y
test de visibilidad frente a polígonos no-fly."""
from __future__ import annotations
import math

Point = tuple[float, float]
EPS = 1e-9


def orient(a: Point, b: Point, c: Point) -> float:
    """Producto vectorial (b-a)x(c-a): >0 giro antihorario, <0 horario, 0 colineales."""
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def on_segment(a: Point, b: Point, p: Point) -> bool:
    """p (colineal con ab) pertenece al segmento ab."""
    return (min(a[0], b[0]) - EPS <= p[0] <= max(a[0], b[0]) + EPS and
            min(a[1], b[1]) - EPS <= p[1] <= max(a[1], b[1]) + EPS)


def segments_intersect(p1: Point, p2: Point, q1: Point, q2: Point) -> bool:
    """Test de intersección de segmentos (incluye contacto y casos colineales)."""
    d1, d2 = orient(q1, q2, p1), orient(q1, q2, p2)
    d3, d4 = orient(p1, p2, q1), orient(p1, p2, q2)
    if ((d1 > EPS and d2 < -EPS) or (d1 < -EPS and d2 > EPS)) and \
       ((d3 > EPS and d4 < -EPS) or (d3 < -EPS and d4 > EPS)):
        return True
    if abs(d1) <= EPS and on_segment(q1, q2, p1):
        return True
    if abs(d2) <= EPS and on_segment(q1, q2, p2):
        return True
    if abs(d3) <= EPS and on_segment(p1, p2, q1):
        return True
    if abs(d4) <= EPS and on_segment(p1, p2, q2):
        return True
    return False


def point_in_polygon(p: Point, poly: list[Point]) -> bool:
    """Ray casting (par-impar)."""
    x, y = p
    inside = False
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        if (y1 > y) != (y2 > y):
            xi = x1 + (y - y1) * (x2 - x1) / (y2 - y1)
            if xi > x:
                inside = not inside
    return inside


def segment_crosses_polygon(a: Point, b: Point, poly: list[Point]) -> bool:
    """El segmento ab toca o atraviesa el polígono (zona no-fly)."""
    n = len(poly)
    for i in range(n):
        if segments_intersect(a, b, poly[i], poly[(i + 1) % n]):
            return True
    mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    return point_in_polygon(mid, poly)


def visible(a: Point, b: Point, polygons: list[list[Point]]) -> bool:
    return not any(segment_crosses_polygon(a, b, poly) for poly in polygons)


def dist_point_segment(p: Point, a: Point, b: Point) -> float:
    ax, ay = a
    bx, by = b
    dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy
    if L2 == 0:
        return math.hypot(p[0] - ax, p[1] - ay)
    t = max(0.0, min(1.0, ((p[0] - ax) * dx + (p[1] - ay) * dy) / L2))
    return math.hypot(p[0] - (ax + t * dx), p[1] - (ay + t * dy))


def convex_hull(points: list[Point]) -> list[int]:
    """Envolvente convexa (Andrew monotone chain). Devuelve índices en sentido antihorario."""
    idx = sorted(range(len(points)), key=lambda i: points[i])
    if len(idx) <= 2:
        return idx
    lower: list[int] = []
    for i in idx:
        while len(lower) >= 2 and orient(points[lower[-2]], points[lower[-1]], points[i]) <= 0:
            lower.pop()
        lower.append(i)
    upper: list[int] = []
    for i in reversed(idx):
        while len(upper) >= 2 and orient(points[upper[-2]], points[upper[-1]], points[i]) <= 0:
            upper.pop()
        upper.append(i)
    return lower[:-1] + upper[:-1]

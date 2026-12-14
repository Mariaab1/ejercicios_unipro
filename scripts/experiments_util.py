"""Utilidades compartidas por los scripts de análisis."""
from common.instance import dominates


def union_front(fronts):
    """Frente no dominado de la unión de varios frentes (réplicas)."""
    pts = sorted({tuple(p) for f in fronts for p in f})
    return [p for p in pts if not any(dominates(q, p) for q in pts)]

"""Verifica que el B&B (sin límite de tiempo) reproduce el frente exacto obtenido por
fuerza bruta sobre todas las permutaciones, en instancias pequeñas (N=7 y N=8)."""
import itertools, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from scripts.generate_instances import build
from common.instance import Instance, ParetoArchive
from exact_bb.bb import solve as bb


def brute(inst):
    arch = ParetoArchive()
    for perm in itertools.permutations(inst.dests):
        D, R, K, vi = inst.evaluate(list(perm))
        if vi == 0:
            arch.add((D, R, K), list(perm))
    return arch.front()


def test():
    for N, seed in ((7, 11), (8, 12), (8, 13)):
        inst = Instance(build(N, seed))
        ref = brute(inst)
        got = bb(inst, time_limit=600).front()
        assert ref == got, (N, seed, ref, got)
        print(f"N={N} seed={seed}: frente exacto coincide ({len(ref)} soluciones)")


if __name__ == "__main__":
    test()

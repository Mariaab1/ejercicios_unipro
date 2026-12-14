"""Regenera las gráficas a partir de results/results.json (sin volver a ejecutar los algoritmos)."""
import glob, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from scripts.make_plots import make_all

res = json.load(open("results/results.json", encoding="utf-8"))
paths = sorted(glob.glob("instances/*.json"), key=lambda p: int(''.join(c for c in os.path.basename(p) if c.isdigit())))
make_all(res, paths, "results")

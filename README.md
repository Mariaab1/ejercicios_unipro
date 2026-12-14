# Planificación multiobjetivo de rutas de drones en entornos urbanos

Actividad 2 (UPBINFO22). TSP multiobjetivo sobre un grafo dirigido ponderado con zonas
no-fly, resuelto con tres enfoques: Branch-and-Bound, algoritmo geométrico y recocido simulado.

## Ejecución (un comando)

```bash
pip install -r requirements.txt
make run                      # o: python3 main.py
```

Otros usos:

```bash
python3 main.py instances/drones_N15.json --reps 5 --bb-time 10   # una instancia concreta
python3 scripts/generate_instances.py --sizes 10 15 20 25         # regenerar dataset
make test                                                         # B&B == fuerza bruta (N=7,8)
```

`main.py` acepta cualquier fichero de instancia `.json` con el formato descrito abajo.

## Estructura

| Carpeta | Contenido |
|---|---|
| `common/` | Geometría (intersección de segmentos, visibilidad, envolvente convexa), modelo del grafo, evaluación de rutas, archivo de Pareto, métricas (hipervolumen 3D exacto, diversidad) |
| `exact_bb/` | Backtracking / Branch-and-Bound multiobjetivo con poda por cotas |
| `geo_heuristic/` | Envolvente convexa + inserción más barata + 2-opt/or-opt con test de visibilidad |
| `metaheuristic/` | Recocido simulado multiobjetivo por escalarización |
| `instances/` | Dataset: `drones_N{10,15,20,25}.json` (4 polígonos no-fly cada una) |
| `results/` | `results.json`, `summary.csv`, gráficas `.png` |
| `tests/` | Verificación del B&B contra fuerza bruta |

## Formato de instancia (.json)

```json
{"name": "...", "capacity": 260.0, "hub": [x, y],
 "destinations": [[x, y], ...], "stations": [[x, y], ...],
 "polygons": [[[x, y], ...], ...],
 "risk_zones": [{"x":..,"y":..,"radius":..,"weight":..}], "wind": [wx, wy]}
```

Los pesos de cada arco `<distancia, riesgo, consumo>` se calculan a partir de la geometría
(riesgo = integral de la densidad de zonas sensibles; consumo = distancia modulada por el
viento, lo que hace el grafo dirigido). Un arco existe sólo si no cruza ningún polígono.

## Objetivos y restricciones

Minimizar (distancia, riesgo, nº de recargas). La batería (capacidad `capacity`) es una
restricción: cuando no alcanza, la ruta se desvía por la estación de recarga más barata.
Resultados: frente de Pareto aproximado por algoritmo, tiempo medio (5 réplicas, semillas 0..4),
memoria pico (`tracemalloc`), hipervolumen normalizado y diversidad.

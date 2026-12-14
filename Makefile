PY ?= python3

.PHONY: run instances test clean

# Un único comando: regenera instancias (si faltan) y ejecuta los tres algoritmos + gráficas
run:
	@test -f instances/drones_N10.json || $(PY) scripts/generate_instances.py
	$(PY) main.py

instances:
	$(PY) scripts/generate_instances.py

test:
	$(PY) tests/test_bb_exact.py

clean:
	rm -rf results __pycache__ */__pycache__

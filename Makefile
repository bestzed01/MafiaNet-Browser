.PHONY: run test clean
run:
	python server.py

test:
	python -m unittest discover -s tests -v

clean:
	find . -type d -name __pycache__ -prune -exec rm -rf {} +

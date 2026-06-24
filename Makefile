.PHONY: run install test sync-courses reset-data clean

install:
	python -m pip install -r requirements.txt

run:
	python run.py

test:
	python -m pytest -q

sync-courses:
	python scripts/sync_courses.py

reset-data:
	python scripts/reset_user_data.py

clean:
	find . -type d -name __pycache__ -prune -exec rm -rf {} +
	rm -rf .pytest_cache

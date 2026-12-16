run:
	./run.sh
test:
	python -m pytest -q
data:
	python data/generate_test_data.py
eval:
	python eval/evaluate.py

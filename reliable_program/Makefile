.PHONY: run test clean help

DURATION ?= 60

help:
	@echo "Доступные команды:"
	@echo "  make run [DURATION=60] - Запустить сбор данных (по умолчанию 60 секунд)"
	@echo "  make test              - Запустить тесты"
	@echo "  make clean             - Удалить CSV-файлы и кэш Python"

run:
	python3 main.py --duration $(DURATION)

test:
	python3 -m unittest discover -s tests -v

clean:
	find . -type d -name "__pycache__" -exec rm -rf {} +
	rm -rf .pytest_cache temp_pressure.csv accel.csv

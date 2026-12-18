.PHONY: install run test coverage clean help

help:
	@echo "Доступные команды:"
	@echo "  make install   - Установить зависимости для тестов (pytest, pytest-cov)"
	@echo "  make run       - Запустить интерпретатор (пример: make run FILE=examples/single_led.glow [PORT=/dev/pts/13])"
	@echo "  make test      - Запустить тесты"
	@echo "  make coverage  - Запустить тесты и показать процент покрытия"
	@echo "  make clean     - Очистить временные файлы и кэш"

install:
	python3 -m pip install pytest pytest-cov

run:
	@if [ -n "$(PORT)" ]; then \
		python3 main.py "$(FILE)" --port "$(PORT)"; \
	else \
		python3 main.py "$(FILE)"; \
	fi

test:
	python3 -m pytest -v

coverage:
	python3 -m coverage run -m pytest -v
	python3 -m coverage report -m

clean:
	find . -type d -name "__pycache__" -exec rm -rf {} +
	rm -rf .pytest_cache htmlcov .coverage

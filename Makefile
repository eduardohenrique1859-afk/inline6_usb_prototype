# Makefile para automação do projeto INLINE6 USB

.PHONY: help install test test-unit test-integration test-coverage lint clean dev-setup check-hardware

help:  ## Mostra esta ajuda
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-20s\033[0m %s\n", $$1, $$2}'

install:  ## Instala dependências
	python -m pip install --upgrade pip
	pip install -r requirements.txt

dev-setup:  ## Configuração completa do ambiente de desenvolvimento
	python -m venv .venv
	. .venv/bin/activate && $(MAKE) install
	@echo "Ambiente configurado! Execute: source .venv/bin/activate"

test:  ## Executa todos os testes
	pytest

test-unit:  ## Executa apenas testes unitários
	pytest -m "not integration" tests/

test-integration:  ## Executa testes de integração
	pytest -m "integration" tests/ || pytest tests/test_integration.py

test-coverage:  ## Executa testes com relatório de cobertura detalhado
	pytest --cov=src --cov-report=term-missing --cov-report=html

test-verbose:  ## Executa testes em modo verboso
	pytest -v -s

lint:  ## Verifica qualidade do código
	python -m py_compile src/*.py
	python -m py_compile tests/*.py
	@echo "✅ Todos os arquivos passaram na verificação de sintaxe"

syntax-check:  ## Verifica apenas sintaxe
	@echo "Verificando sintaxe dos arquivos Python..."
	@for file in src/*.py tests/*.py; do \
		echo "Verificando $$file..."; \
		python -m py_compile $$file || exit 1; \
	done
	@echo "✅ Sintaxe OK em todos os arquivos"

clean:  ## Remove arquivos temporários e cache
	find . -type f -name "*.pyc" -delete
	find . -type d -name "__pycache__" -exec rm -rf {} +
	find . -type d -name "*.egg-info" -exec rm -rf {} +
	rm -rf htmlcov/
	rm -rf .coverage
	rm -rf .pytest_cache/

check-hardware:  ## Verifica se dispositivo INLINE6 está conectado
	@echo "Verificando dispositivos USB conectados..."
	lsusb | grep -i "0afe:0004" || echo "⚠️  INLINE6 não detectado"
	@echo "Verificando regras udev..."
	ls -la /etc/udev/rules.d/*inline6* 2>/dev/null || echo "⚠️  Regras udev não encontradas"

demo-list:  ## Demonstra listagem de dispositivos
	python -m src.cli list

demo-info:  ## Demonstra info do dispositivo (index 0)
	python -m src.cli info --index 0

demo-read:  ## Demonstra leitura de dados
	python -m src.cli read --size 64 --timeout 200

install-udev:  ## Instala regras udev (requer sudo)
	sudo cp udev/99-cummins-inline6.rules /etc/udev/rules.d/
	sudo udevadm control --reload-rules
	sudo udevadm trigger
	@echo "✅ Regras udev instaladas. Replugue o dispositivo."

permissions:  ## Configura permissões do usuário
	sudo usermod -a -G plugdev $$USER
	@echo "✅ Usuário adicionado ao grupo plugdev"
	@echo "⚠️  Faça logout/login ou reinicie para aplicar"

full-setup:  ## Setup completo: ambiente + dependências + permissões
	$(MAKE) dev-setup
	$(MAKE) install-udev
	$(MAKE) permissions
	@echo "🎉 Setup completo!"

validate:  ## Validação completa do projeto
	$(MAKE) syntax-check
	$(MAKE) test
	$(MAKE) lint
	@echo "🎉 Projeto validado com sucesso!"

# Targets avançados
stress-test:  ## Teste de stress (múltiplas execuções)
	@for i in {1..10}; do \
		echo "Execução $$i/10..."; \
		pytest tests/test_inline6_usb.py::TestInline6USB::test_discover_empty -q || exit 1; \
	done
	@echo "✅ Teste de stress concluído"

profile-tests:  ## Profile dos testes (tempo de execução)
	pytest --durations=10

ci-test:  ## Testes para CI/CD (sem cobertura HTML)
	pytest --cov=src --cov-report=term --cov-fail-under=85
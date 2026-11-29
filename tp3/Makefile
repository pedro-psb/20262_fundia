TEX_WORKDIR = $(CURDIR)/docs
BUILD_DIR = $(TEX_WORKDIR)/_build
OUT_DIR = $(CURDIR)/pdf
TEX_FILES = $(TEX_WORKDIR)/*.tex
ZIP_FILE = $(CURDIR)/tp3.zip
NOTEBOOK = $(CURDIR)/notebook.py
RESULTS_DIR = $(TEX_WORKDIR)/results
SRC_FILES = $(wildcard $(CURDIR)/src/tp3/*.py)
ANALISE_STAMP = $(RESULTS_DIR)/.analise.stamp

# O Hill-Climbing do pgmpy percorre conjuntos de strings; fixar o hash deixa o resultado reprodutível.
export PYTHONHASHSEED := 0

# Imagem TeX Live usada no build final (https://github.com/xu-cheng/latex-docker)
LATEX_IMAGE ?= ghcr.io/xu-cheng/texlive-full:latest
CONTAINER ?= docker
# Em runtime rootless o root do container ja mapeia para o usuario do host;
# caso contrario, roda como o usuario atual para os arquivos gerados nao ficarem como root.
CONTAINER_USER ?= $(if $(shell $(CONTAINER) info 2>/dev/null | grep -iE 'rootless(: *true)?$$'),,--user $(shell id -u):$(shell id -g))

.PHONY: help
help: ## Mostra esta ajuda
	@echo "Uso: make [alvo]"
	@echo ""
	@echo "Alvos disponíveis:"
	@awk 'BEGIN {FS = ":.*?## "} /^[a-zA-Z_-]+:.*?## / {printf "  \033[36m%-20s\033[0m %s\n", $$1, $$2}' $(MAKEFILE_LIST)

.PHONY: format
format: ## Formata o código com ruff
	uv run ruff format src tests notebook.py
	uv run ruff check --fix src tests notebook.py

.PHONY: lint
lint: ## Roda o linter (ruff), o checador de tipos (mypy) e o marimo check
	uv run ruff check src tests notebook.py
	uv run mypy
	uv run marimo check $(NOTEBOOK)

.PHONY: test
test: ## Roda os testes com pytest
	uv run pytest tests -v

.PHONY: notebook
notebook: ## Abre o notebook no editor do marimo (recarrega ao editar notebook.py e src/)
	uv run marimo edit --watch $(NOTEBOOK)

.PHONY: notebook-html
notebook-html: ## Exporta o notebook executado para pdf/notebook.html
	mkdir -p $(OUT_DIR)
	uv run marimo export html $(NOTEBOOK) -o $(OUT_DIR)/notebook.html

.PHONY: analise
analise: $(ANALISE_STAMP) ## Roda o notebook e gera tabelas e figuras em docs/results

$(ANALISE_STAMP): $(NOTEBOOK) $(SRC_FILES)
	uv run python $(NOTEBOOK)
	touch $@

.PHONY: docs
docs: docs-clean analise ## Build final da documentacao/relatorio (via container)
	@# MSYS_NO_PATHCONV evita que o Git Bash (Windows) reescreva os caminhos /workdir e /tmp
	MSYS_NO_PATHCONV=1 $(CONTAINER) run --rm \
		$(CONTAINER_USER) -e HOME=/tmp \
		-v $(CURDIR):/workdir:z -w /workdir/docs \
		$(LATEX_IMAGE) \
		latexmk -interaction=nonstopmode -halt-on-error

.PHONY: docs-live
docs-live: docs-clean analise ## Build-dinamico da documentacao/relatorio (nativo)
	cd $(TEX_WORKDIR) && latexmk -pvc

.PHONY: docs-clean
docs-clean: ## Remove os artefatos de build do relatorio
	rm -rf $(BUILD_DIR) $(OUT_DIR)

.PHONY: results-clean
results-clean: ## Remove as tabelas e figuras geradas pelo notebook
	rm -rf $(RESULTS_DIR)

.PHONY: docs-format
docs-format: ## Formata os arquivos .tex com latexindent
	mkdir -p $(BUILD_DIR)
	for f in $(TEX_FILES); do \
		latexindent -w -s -c=$(BUILD_DIR) "$$f"; \
	done

.PHONY: zip
zip: ## Empacota src, tests, data, notebook, pyproject.toml e README.md em um .zip
	rm -f $(ZIP_FILE)
	zip -r $(ZIP_FILE) src tests data notebook.py pyproject.toml uv.lock README.md -x '*__pycache__*' -x '*.pyc'

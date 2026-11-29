# TP3

Grupo: Pedro Pessoa, Diogo Muzzi, Paulo Gomes
Disciplina: Fundamentos de Inteligência Artificial

Redes bayesianas sobre o [Student Alcohol Consumption](https://www.kaggle.com/datasets/uciml/student-alcohol-consumption) (cópia do *Student Performance* do UCI). Os CSVs ficam em `data/`.
A análise está no notebook [marimo](https://marimo.io) `notebook.py`, que grava as tabelas e figuras do relatório em `docs/results/`.

## Marimo

O [marimo](https://marimo.io) é um notebook Python, como o Jupyter, mas com algumas diferenças:

- **Reativo:** ao editar uma célula, as células que dependem dela rodam de novo automaticamente. Não há estado escondido nem dependência da ordem em que as células foram executadas.
- **Arquivo `.py` puro:** o notebook é um script Python comum, e não um JSON com saídas embutidas. Isso dá diffs legíveis no git e permite rodá-lo com `python notebook.py`, que é o que o `make analise` faz.
- **Restrições:** cada variável só pode ser definida em uma célula. Variáveis que começam com `_` são locais à célula.

## Uso

```sh
uv sync
make notebook   # abre o notebook no editor
make analise    # roda o notebook e gera docs/results/
make test
make lint
make docs       # relatório em pdf/ (requer docker); make docs-live para build nativo
make help       # demais targets
```


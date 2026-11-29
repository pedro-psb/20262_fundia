# AGENTS.md

Guia para quem edita este projeto, pessoa ou agente de IA. O ponto central é
como iterar no notebook marimo (`notebook.py`) sem perder edições.

## Visão geral

- `notebook.py`: notebook marimo com toda a análise; grava tabelas e figuras em
  `docs/results/`.
- `src/tp3/`: lógica reutilizável (dados, estrutura, gráficos, exportação), com
  testes em `tests/`.
- `docs/`: relatório LaTeX. As seções contêm roteiros em comentários; o texto é
  escrito pelo grupo.
- `data/`: CSVs do conjunto (cópia do UCI).

Comandos principais: `make notebook`, `make analise`, `make test`, `make lint`
(`make help` lista todos).

## Como o marimo lida com edições no arquivo

O notebook é um arquivo `.py`, e duas partes podem escrevê-lo:

1. **o editor no navegador** (`make notebook`), que salva sozinho: com
   `save.autosave = "after_delay"` (padrão), ele grava a versão em memória
   1 s depois de qualquer mudança;
2. **um editor de texto ou agente**, que altera `notebook.py` diretamente.

Com `--watch` (usado pelo `make notebook`), o navegador recarrega o arquivo
quando ele muda em disco. O problema é a corrida entre os dois: se o
navegador salvar a versão antiga depois que o arquivo foi alterado, as
edições externas são sobrescritas ou mescladas, e aparecem **células
duplicadas** ou **seções que somem**.

Por isso, **este projeto desliga o autosave** (`[tool.marimo.save]` no
`pyproject.toml`): o navegador só grava o arquivo com **Ctrl+S**. Ainda assim,
salvar no navegador depois de uma edição externa sobrescreve essa edição;
recarregue antes de salvar.

Outras configurações que afetam o que se vê (em `~/.config/marimo/marimo.toml`
ou em `[tool.marimo]` no `pyproject.toml`, que tem precedência):

| Configuração | Efeito |
| --- | --- |
| `runtime.auto_instantiate = false` | ao abrir, nenhuma célula roda; só o markdown puro aparece |
| `runtime.watcher_on_save = "lazy"` | células alteradas no arquivo ficam marcadas como desatualizadas, sem rodar |
| `runtime.auto_reload = "autorun"` (neste projeto) | mudanças em `src/tp3/` reexecutam as células que usam o módulo |

## Boas práticas

### Um escritor por vez

- Antes de pedir a um agente que edite o notebook, **salve (Ctrl+S) ou descarte
  as mudanças no navegador**. Não edite no navegador enquanto o agente
  trabalha, e não salve no navegador antes de a edição externa ser recarregada.
- Para o agente: só edite `notebook.py` quando o usuário não estiver editando
  no navegador. Se o usuário relatar duplicatas, confira o arquivo em disco
  (ele é a fonte de verdade) antes de editar de novo.
- Depois de mudanças grandes na estrutura (células criadas, removidas ou
  reordenadas), **reinicie o editor** (Ctrl+C e `make notebook`) em vez de
  confiar no recarregamento: o `--watch` lida bem com edições pontuais, mas
  pode se confundir ao casar células muito alteradas.
- Se aparecerem duplicatas: feche o editor, confira `notebook.py` (por exemplo
  com `git diff`), corrija o arquivo e reabra.

### Coloque a lógica em `src/tp3/`, não no notebook

- Funções e cálculos vão para o pacote, com testes. O notebook só chama o
  pacote, mostra os resultados e explica.
- Mudanças no pacote não tocam em `notebook.py`, então não há conflito com o
  navegador, e o `auto_reload` reexecuta as células afetadas.

### Estrutura das células

- **Títulos e texto explicativo em células de markdown puro** (que dependem só
  de `mo`). Como `auto_instantiate = false`, células que dependem de dados ficam
  vazias até rodar; um título dentro delas "some" ao abrir o notebook.
- Valores calculados (contagens, correlações, listas) ficam em células próprias,
  logo abaixo do texto.
- Cada variável global é definida em uma única célula; variáveis locais começam
  com `_`.
- Células de texto usam `@app.cell(hide_code=True)`.

### Depois de editar o notebook

```sh
make lint                 # ruff, mypy e marimo check (sintaxe e grafo de células)
make analise              # roda o notebook como script; falha se alguma célula falhar
```

`make analise` só roda quando `notebook.py` ou `src/tp3/` mudaram; para forçar,
use `make results-clean analise`.

### Reprodutibilidade

O Hill-Climbing do pgmpy depende da ordem de iteração de conjuntos de strings,
que muda com a semente de hash do Python. Rode sempre pelo `make`, que fixa
`PYTHONHASHSEED=0`; o notebook mostra um aviso se ela não estiver fixada.

## Convenções

- Textos, nomes e comentários em português.
- Código e testes não citam o enunciado (equações, seções, figuras) nem trazem
  TODOs ou divisão de tarefas.
- O relatório não deve conter texto gerado do zero por IA: o agente pode
  estruturar, revisar e gerar tabelas e figuras, mas a redação é do grupo.

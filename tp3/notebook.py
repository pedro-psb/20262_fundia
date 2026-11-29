import marimo

__generated_with = "0.26.0"
app = marimo.App(width="medium", app_title="TP3 - Redes Bayesianas")


@app.cell
def _():
    import marimo as mo
    import matplotlib.pyplot as plt
    import numpy as np
    import pandas as pd

    from tp3 import dados, estrutura, grafico, relatorio

    return dados, estrutura, grafico, mo, np, pd, plt, relatorio


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    # Redes bayesianas no diagnóstico de câncer de mama

    Conjunto *Breast Cancer Wisconsin (Diagnostic)*, conhecido como **WDBC**
    (*Wisconsin Diagnostic Breast Cancer*): 569 tumores descritos por medidas
    dos núcleos celulares em imagens de punção aspirativa por agulha fina, com o
    diagnóstico (benigno ou maligno). Foi publicado no **UCI** *Machine Learning
    Repository*, mantido pela Universidade da Califórnia em Irvine. O
    [dataset do Kaggle](https://www.kaggle.com/datasets/uciml/breast-cancer-wisconsin-data)
    é uma cópia dele, e aqui os dados vêm da cópia embutida no scikit-learn.

    Tabelas e figuras usadas no relatório são gravadas em `docs/results/`.
    """)


@app.cell
def _(mo):
    RESULTADOS = mo.notebook_dir() / "docs" / "results"
    SEMENTE = 0
    return RESULTADOS, SEMENTE


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Dados e pré-processamento

    ### Conjunto original
    """)


@app.cell
def _(dados):
    preprocessamento = dados.preprocessar()
    wdbc = preprocessamento.wdbc
    wdbc.head()
    return preprocessamento, wdbc


@app.cell
def _(dados, mo, wdbc):
    _faltantes = int(dados.valores_faltantes(wdbc).sum())
    _classes = wdbc["diagnosis"].value_counts()
    mo.md(f"""
    - {wdbc.shape[0]} amostras, {wdbc.shape[1] - 1} atributos contínuos e o diagnóstico;
    - valores faltantes: {_faltantes};
    - benignos: {_classes["B"]} ({_classes["B"] / len(wdbc):.1%}),
      malignos: {_classes["M"]} ({_classes["M"] / len(wdbc):.1%}).
    """)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ### Seleção de variáveis

    Cada medida aparece três vezes (média, erro padrão e pior valor). A média e o
    pior valor de uma mesma medida são fortemente correlacionados, e perímetro e
    área são praticamente funções do raio.
    """)


@app.cell
def _(dados, pd, wdbc):
    correlacao_estatisticas = pd.DataFrame(
        {
            "medida": list(dados.MEDIDAS.values()),
            "mean x worst": [
                wdbc[dados.coluna_wdbc(m, "mean")].corr(wdbc[dados.coluna_wdbc(m, "worst")])
                for m in dados.MEDIDAS
            ],
            "mean x se": [
                wdbc[dados.coluna_wdbc(m, "mean")].corr(wdbc[dados.coluna_wdbc(m, "se")])
                for m in dados.MEDIDAS
            ],
        }
    )
    correlacao_estatisticas
    return (correlacao_estatisticas,)


@app.cell
def _(dados, np, plt, wdbc):
    _medias = wdbc[[dados.coluna_wdbc(m) for m in dados.MEDIDAS]]
    _medias.columns = list(dados.MEDIDAS.values())
    _corr = _medias.corr()
    figura_correlacao, _ax = plt.subplots(figsize=(6.5, 5.5))
    _im = _ax.imshow(_corr, cmap="RdBu_r", vmin=-1, vmax=1)
    _ax.set_xticks(range(len(_corr)), _corr.columns, rotation=60, ha="right")
    _ax.set_yticks(range(len(_corr)), _corr.columns)
    for (_i, _j), _v in np.ndenumerate(_corr.to_numpy()):
        _ax.text(_j, _i, f"{_v:.2f}", ha="center", va="center", fontsize=7)
    figura_correlacao.colorbar(_im, ax=_ax, shrink=0.8, label="correlação de Pearson")
    figura_correlacao.tight_layout()
    figura_correlacao
    return (figura_correlacao,)


@app.cell
def _(preprocessamento):
    selecionado = preprocessamento.selecionado
    selecionado.describe().T
    return (selecionado,)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ### Discretização

    Cada variável contínua é dividida em três faixas de mesma frequência
    (tercis): `baixo`, `medio` e `alto`.
    """)


@app.cell
def _(dados, pd, preprocessamento):
    discreto = preprocessamento.discreto
    tabela_limites = pd.DataFrame(
        [
            {
                "variavel": _v,
                "descricao": dados.DESCRICOES[_v],
                "tercil 1": _l[1],
                "tercil 2": _l[2],
            }
            for _v, _l in preprocessamento.limites.items()
        ]
    )
    tabela_limites
    return discreto, tabela_limites


@app.cell
def _(dados, plt, preprocessamento, selecionado):
    _variaveis = list(preprocessamento.limites)
    figura_discretizacao, _eixos = plt.subplots(2, 4, figsize=(12, 5.5))
    for _ax, _v in zip(_eixos.flat, _variaveis, strict=True):
        for _classe, _cor in zip(dados.CLASSES, ("#4a6fa5", "#b03a2e"), strict=True):
            _ax.hist(
                selecionado.loc[selecionado[dados.ALVO] == _classe, _v],
                bins=30,
                alpha=0.55,
                color=_cor,
                label=_classe,
            )
        for _corte in preprocessamento.limites[_v][1:-1]:
            _ax.axvline(_corte, color="#333", ls="--", lw=1)
        _ax.set_title(_v)
        _ax.set_yticks([])
    _eixos.flat[0].legend()
    figura_discretizacao.tight_layout()
    figura_discretizacao
    return (figura_discretizacao,)


@app.cell
def _(dados, discreto, pd):
    distribuicao_por_classe = pd.concat(
        {
            _v: pd.crosstab(discreto[_v], discreto[dados.ALVO], normalize="index")["maligno"]
            for _v in discreto.columns
            if _v != dados.ALVO
        },
        axis=1,
    ).T
    distribuicao_por_classe.columns = [f"P(maligno | {c})" for c in distribuicao_por_classe]
    distribuicao_por_classe
    return (distribuicao_por_classe,)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Aprendizado de estrutura

    - **Hill-Climbing** com score BIC (busca local sobre DAGs, com lista tabu,
      a partir do grafo vazio);
    - **PC** com teste qui-quadrado de independência condicional
      ($\alpha = 0{,}01$), que devolve um PDAG: arestas tracejadas são as que
      os testes não permitem orientar.
    """)


@app.cell
def _(discreto, estrutura):
    rede_hc = estrutura.aprender_hill_climbing(discreto, score="bic-d")
    rede_pc = estrutura.aprender_pc(discreto, significancia=0.01, teste="chi_square")
    return rede_hc, rede_pc


@app.cell
def _(grafico, plt, rede_hc, rede_pc):
    _pos = grafico.posicoes(rede_hc.nos | rede_pc.nos)
    figura_hc, _ax = plt.subplots(figsize=(5.5, 5.2))
    grafico.desenhar(rede_hc, _ax, "Hill-Climbing (BIC)", _pos)
    figura_pc, _ax = plt.subplots(figsize=(5.5, 5.2))
    grafico.desenhar(rede_pc, _ax, "PC (qui-quadrado)", _pos)
    return figura_hc, figura_pc


@app.cell
def _(figura_hc, figura_pc, mo):
    mo.hstack([figura_hc, figura_pc])


@app.cell
def _(discreto, estrutura, pd, rede_hc, rede_pc):
    tabela_scores = pd.DataFrame(
        [
            {
                "metodo": _nome,
                "dirigidas": len(_g.dirigidas),
                "nao dirigidas": len(_g.nao_dirigidas),
                "BIC": estrutura.score_bic(discreto, _g),
            }
            for _nome, _g in [("Hill-Climbing", rede_hc), ("PC", rede_pc)]
        ]
    )
    tabela_scores
    return (tabela_scores,)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ### Comparação entre as estruturas
    """)


@app.cell
def _(estrutura, grafico, rede_hc, rede_pc):
    comparacao_hc_pc = estrutura.comparar(rede_hc, rede_pc)
    figura_comparacao_hc_pc = grafico.figura_comparacao(
        rede_hc, rede_pc, "Hill-Climbing (BIC)", "PC (qui-quadrado)", comparacao_hc_pc
    )
    figura_comparacao_hc_pc
    return comparacao_hc_pc, figura_comparacao_hc_pc


@app.cell
def _(comparacao_hc_pc, pd):
    tabela_comparacao = pd.DataFrame([{"par": "HC x PC", **comparacao_hc_pc.resumo()}])
    tabela_comparacao
    return (tabela_comparacao,)


@app.cell
def _(dados, estrutura, mo, rede_hc, rede_pc):
    _mb_hc = sorted(estrutura.cobertor_de_markov(rede_hc, dados.ALVO))
    _mb_pc = sorted(estrutura.cobertor_de_markov(rede_pc, dados.ALVO))
    mo.md(f"""
    Cobertor de Markov de `{dados.ALVO}`:

    - Hill-Climbing: {", ".join(_mb_hc)}
    - PC: {", ".join(_mb_pc)}
    """)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ### Estabilidade das arestas

    Frequência de cada aresta em 100 reamostragens *bootstrap* dos dados.
    Arestas frequentes no esqueleto mas com orientação dividida indicam
    estruturas equivalentes em verossimilhança.
    """)


@app.cell
def _(SEMENTE, discreto, estrutura):
    estabilidade_hc = estrutura.estabilidade_bootstrap(
        discreto, estrutura.aprender_hill_climbing, n_amostras=100, semente=SEMENTE
    )
    estabilidade_pc = estrutura.estabilidade_bootstrap(
        discreto, estrutura.aprender_pc, n_amostras=100, semente=SEMENTE
    )
    return estabilidade_hc, estabilidade_pc


@app.cell
def _(estabilidade_hc, estabilidade_pc, mo):
    mo.ui.tabs(
        {
            "Hill-Climbing": mo.ui.table(estabilidade_hc, selection=None),
            "PC": mo.ui.table(estabilidade_pc, selection=None),
        }
    )


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Exportação para o relatório
    """)


@app.cell
def _(
    RESULTADOS,
    correlacao_estatisticas,
    distribuicao_por_classe,
    estabilidade_hc,
    estabilidade_pc,
    figura_comparacao_hc_pc,
    figura_correlacao,
    figura_discretizacao,
    figura_hc,
    figura_pc,
    mo,
    relatorio,
    tabela_comparacao,
    tabela_limites,
    tabela_scores,
):
    def _tres(x):
        return f"{x:.3g}"

    def _pct(x):
        return f"{100 * x:.0f}\\%"

    def _estabilidade(tabela):
        _t = tabela[tabela["frequencia"] >= 0.1].copy()
        _t.insert(0, "aresta", _t["u"] + " -- " + _t["v"])
        return _t.drop(columns=["u", "v"])

    _maligno = distribuicao_por_classe.reset_index(names="variavel")
    _arquivos = [
        relatorio.salvar_tabela(
            tabela_limites,
            RESULTADOS / "tab-variaveis.tex",
            {"tercil 1": _tres, "tercil 2": _tres},
        ),
        relatorio.salvar_tabela(
            correlacao_estatisticas, RESULTADOS / "tab-correlacao-estatisticas.tex"
        ),
        relatorio.salvar_tabela(
            _maligno,
            RESULTADOS / "tab-maligno-por-faixa.tex",
            {c: _pct for c in _maligno.columns[1:]},
        ),
        relatorio.salvar_tabela(
            tabela_scores, RESULTADOS / "tab-scores.tex", {"BIC": lambda x: f"{x:.1f}"}
        ),
        relatorio.salvar_tabela(tabela_comparacao, RESULTADOS / "tab-comparacao.tex"),
        relatorio.salvar_tabela(
            _estabilidade(estabilidade_hc),
            RESULTADOS / "tab-estabilidade-hc.tex",
            {c: _pct for c in ["frequencia", "u->v", "v->u", "u-v"]},
        ),
        relatorio.salvar_tabela(
            _estabilidade(estabilidade_pc),
            RESULTADOS / "tab-estabilidade-pc.tex",
            {c: _pct for c in ["frequencia", "u->v", "v->u", "u-v"]},
        ),
        relatorio.salvar_figura(figura_correlacao, RESULTADOS / "correlacao.png"),
        relatorio.salvar_figura(figura_discretizacao, RESULTADOS / "discretizacao.png"),
        relatorio.salvar_figura(figura_hc, RESULTADOS / "rede-hc.png"),
        relatorio.salvar_figura(figura_pc, RESULTADOS / "rede-pc.png"),
        relatorio.salvar_figura(figura_comparacao_hc_pc, RESULTADOS / "comparacao-hc-pc.png"),
    ]
    mo.md("\n".join(f"- `{a.relative_to(RESULTADOS.parent.parent)}`" for a in _arquivos))


if __name__ == "__main__":
    app.run()

import marimo

__generated_with = "0.26.0"
app = marimo.App(width="medium", app_title="TP3 - Redes Bayesianas")


@app.cell
def _():
    import marimo as mo
    import matplotlib.pyplot as plt
    import numpy as np
    import pandas as pd

    from tp3 import dados, elicitacao, estrutura, grafico, relatorio

    return dados, elicitacao, estrutura, grafico, mo, np, pd, plt, relatorio


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    # Redes bayesianas no consumo de álcool e desempenho de estudantes

    Conjunto *Student Performance* (Cortez e Silva, 2008), publicado no **UCI**
    *Machine Learning Repository* (mantido pela Universidade da Califórnia em
    Irvine) e redistribuído no Kaggle como
    [*Student Alcohol Consumption*](https://www.kaggle.com/datasets/uciml/student-alcohol-consumption).
    São alunos do ensino secundário de duas escolas portuguesas, descritos por
    atributos demográficos, familiares, escolares, sociais (inclusive consumo de
    álcool) e pelas notas dos três períodos. Há um arquivo por disciplina
    (português e matemática); usamos o de português, que tem mais alunos. Os CSVs
    ficam em `data/`.

    Tabelas e figuras usadas no relatório são gravadas em `docs/results/`.
    """)


@app.cell
def _(mo):
    RESULTADOS = mo.notebook_dir() / "docs" / "results"
    SEMENTE = 0
    DISCIPLINA = "por"
    VARIAVEIS_DE_INTERESSE = ("Dalc", "Walc", "G3")
    return DISCIPLINA, RESULTADOS, SEMENTE, VARIAVEIS_DE_INTERESSE


@app.cell(hide_code=True)
def _(mo):
    import os

    mo.stop(
        os.environ.get("PYTHONHASHSEED") == "0",
        mo.callout(
            mo.md(
                "`PYTHONHASHSEED` não está fixado: o Hill-Climbing pode chegar a estruturas "
                "diferentes a cada execução. Abra o notebook com `make notebook`."
            ),
            kind="warn",
        ),
    )


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Dados e pré-processamento

    ### Conjunto original
    """)


@app.cell
def _(DISCIPLINA, dados):
    preprocessamento = dados.preprocessar(DISCIPLINA)
    original = preprocessamento.original
    original.head()
    return original, preprocessamento


@app.cell
def _(dados, mo, original, pd):
    _faltantes = int(dados.valores_faltantes(original).sum())
    _tipos = pd.Series([dados.tipo(_v, original) for _v in original.columns]).value_counts()
    mo.md(f"""
    - {original.shape[0]} alunos e {original.shape[1]} variáveis
      ({", ".join(f"{_n} {_t}s" for _t, _n in _tipos.items())});
    - valores faltantes: {_faltantes}.
    """)


@app.cell
def _(dados, original, pd, preprocessamento):
    _grupo = {_v: _g for _g, _vs in dados.GRUPOS.items() for _v in _vs}
    tabela_variaveis = pd.DataFrame(
        [
            {
                "variavel": _v,
                "grupo": _grupo[_v],
                "tipo": dados.tipo(_v, original),
                "descricao": dados.DESCRICOES[_v],
                "estados": len(preprocessamento.discreto[_v].cat.categories),
            }
            for _g in dados.GRUPOS.values()
            for _v in _g
        ]
    )
    tabela_variaveis
    return (tabela_variaveis,)


@app.cell
def _(dados, np, original, plt):
    _colunas = [
        _v for _g in dados.GRUPOS.values() for _v in _g if _v in dados.NUMERICAS + dados.ORDINAIS
    ]
    _corr = original[_colunas].corr(method="spearman")
    figura_correlacao, _ax = plt.subplots(figsize=(8, 7))
    _im = _ax.imshow(_corr, cmap="RdBu_r", vmin=-1, vmax=1)
    _ax.set_xticks(range(len(_corr)), _corr.columns, rotation=60, ha="right")
    _ax.set_yticks(range(len(_corr)), _corr.columns)
    for (_i, _j), _r in np.ndenumerate(_corr.to_numpy()):
        _ax.text(_j, _i, f"{_r:.2f}", ha="center", va="center", fontsize=6)
    figura_correlacao.colorbar(_im, ax=_ax, shrink=0.8, label="correlação de Spearman")
    figura_correlacao.tight_layout()
    figura_correlacao
    return (figura_correlacao,)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ### Discretização

    As variáveis numéricas (idade, faltas e notas) são divididas em três faixas
    por quantis (tercis): `baixo`, `medio` e `alto`. Como os valores são inteiros
    e há muitos empates (38% dos alunos não têm faltas), os cortes ficam entre
    valores distintos, escolhidos para deixar as faixas com frequências o mais
    próximas possível. As escalas ordinais curtas (1 a 5, 0 a 4) e as categóricas
    mantêm os níveis originais.
    """)


@app.cell
def _(dados, original, pd, preprocessamento):
    discreto = preprocessamento.discreto

    def _intervalo(valores):
        _lo, _hi = int(valores.min()), int(valores.max())
        _faixa = str(_lo) if _lo == _hi else f"{_lo}--{_hi}"
        return f"{_faixa} ({len(valores)})"

    tabela_discretizacao = pd.DataFrame(
        [
            {
                "variavel": _v,
                **{_f: _intervalo(original.loc[discreto[_v] == _f, _v]) for _f in dados.FAIXAS},
            }
            for _v in dados.NUMERICAS
        ]
    )
    tabela_discretizacao
    return discreto, tabela_discretizacao


@app.cell
def _(dados, original, plt, preprocessamento):
    figura_discretizacao, _eixos = plt.subplots(1, len(dados.NUMERICAS), figsize=(14, 2.8))
    for _ax, _v in zip(_eixos, dados.NUMERICAS, strict=True):
        _contagens = original[_v].value_counts().sort_index()
        _ax.bar(_contagens.index, _contagens.to_numpy(), width=0.85, color="#4a6fa5")
        for _corte in preprocessamento.cortes[_v]:
            _ax.axvline(_corte + 0.5, color="#333", ls="--", lw=1)
        _ax.set_title(_v)
        _ax.set_yticks([])
    figura_discretizacao.tight_layout()
    figura_discretizacao
    return (figura_discretizacao,)


@app.cell(hide_code=True)
def exibir_rede_elicitada(RESULTADOS, elicitacao, grafico, mo, relatorio):
    _rede = elicitacao.rede_elicitada()
    _figura = grafico.figura_rede(_rede, "Estrutura elicitada", grafico.posicoes(_rede))
    relatorio.salvar_figura(_figura, RESULTADOS / "rede-elicitada.png")
    mo.vstack(
        [
            mo.md(f"""
            ## Estrutura elicitada

            Rede parcial com {len(_rede.nos)} variáveis e {len(_rede.dirigidas)} arestas
            dirigidas. As setas representam hipóteses de dependência. A interpretação
            causal exigiria evidências adicionais.
            """),
            _figura,
        ]
    )
    return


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
def _(grafico, rede_hc, rede_pc):
    posicoes = grafico.posicoes(rede_hc, rede_pc)
    figura_hc = grafico.figura_rede(rede_hc, "Hill-Climbing (BIC)", posicoes)
    figura_pc = grafico.figura_rede(rede_pc, "PC (qui-quadrado)", posicoes)
    return figura_hc, figura_pc, posicoes


@app.cell
def _(figura_hc, figura_pc, mo):
    mo.ui.tabs({"Hill-Climbing": figura_hc, "PC": figura_pc})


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
def _(estrutura, grafico, posicoes, rede_hc, rede_pc):
    comparacao_hc_pc = estrutura.comparar(rede_hc, rede_pc)
    figura_comparacao_hc_pc = grafico.figura_comparacao(
        rede_hc, rede_pc, "Hill-Climbing (BIC)", "PC (qui-quadrado)", comparacao_hc_pc, posicoes
    )
    figura_comparacao_hc_pc
    return comparacao_hc_pc, figura_comparacao_hc_pc


@app.cell
def _(comparacao_hc_pc, pd):
    tabela_comparacao = pd.DataFrame([{"par": "HC x PC", **comparacao_hc_pc.resumo()}])
    tabela_comparacao
    return (tabela_comparacao,)


@app.cell
def _(VARIAVEIS_DE_INTERESSE, estrutura, pd, rede_hc, rede_pc):
    tabela_cobertores = pd.DataFrame(
        [
            {
                "variavel": _v,
                **{
                    _nome: ", ".join(sorted(estrutura.cobertor_de_markov(_g, _v))) or "--"
                    for _nome, _g in [("Hill-Climbing", rede_hc), ("PC", rede_pc)]
                },
            }
            for _v in VARIAVEIS_DE_INTERESSE
        ]
    )
    tabela_cobertores
    return (tabela_cobertores,)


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
    estabilidade_hc,
    estabilidade_pc,
    figura_comparacao_hc_pc,
    figura_correlacao,
    figura_discretizacao,
    figura_hc,
    figura_pc,
    mo,
    relatorio,
    tabela_cobertores,
    tabela_comparacao,
    tabela_discretizacao,
    tabela_scores,
    tabela_variaveis,
):
    def _pct(x):
        return f"{100 * x:.0f}\\%"

    def _sem_escape(x):
        return str(x)

    def _estabilidade(tabela):
        _t = tabela[tabela["frequencia"] >= 0.3].copy()
        _t.insert(0, "aresta", _t["u"] + " -- " + _t["v"])
        return _t.drop(columns=["u", "v"])

    _orientacoes = {c: _pct for c in ["frequencia", "u->v", "v->u", "u-v"]}
    _arquivos = [
        relatorio.salvar_tabela(tabela_variaveis, RESULTADOS / "tab-variaveis.tex"),
        relatorio.salvar_tabela(
            tabela_discretizacao,
            RESULTADOS / "tab-discretizacao.tex",
            {_f: _sem_escape for _f in ("baixo", "medio", "alto")},
        ),
        relatorio.salvar_tabela(
            tabela_scores, RESULTADOS / "tab-scores.tex", {"BIC": lambda x: f"{x:.1f}"}
        ),
        relatorio.salvar_tabela(tabela_comparacao, RESULTADOS / "tab-comparacao.tex"),
        relatorio.salvar_tabela(tabela_cobertores, RESULTADOS / "tab-cobertores.tex"),
        relatorio.salvar_tabela(
            _estabilidade(estabilidade_hc), RESULTADOS / "tab-estabilidade-hc.tex", _orientacoes
        ),
        relatorio.salvar_tabela(
            _estabilidade(estabilidade_pc), RESULTADOS / "tab-estabilidade-pc.tex", _orientacoes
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

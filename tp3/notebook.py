import marimo

__generated_with = "0.26.0"
app = marimo.App(width="medium", app_title="TP3 - Redes Bayesianas")


@app.cell
def _():
    import marimo as mo
    import matplotlib.pyplot as plt
    import pandas as pd

    from tp3 import dados, elicitacao, estrutura, explicabilidade, grafico, inferencia, relatorio

    return (
        dados,
        elicitacao,
        estrutura,
        explicabilidade,
        grafico,
        inferencia,
        mo,
        pd,
        plt,
        relatorio,
    )


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    # Redes bayesianas no consumo de álcool e desempenho de estudantes

    Este notebook reproduz toda a análise do trabalho:

    1. **Domínio e dados**: origem do conjunto, tipos e grupos de variáveis;
    2. **Pré-processamento**: valores faltantes, discretização e codificação;
    3. **Estrutura elicitada**: hipóteses de dependência para uma rede parcial;
    4. **Aprendizado de estrutura**: Hill-Climbing e PC, comparação e estabilidade;
    5. **Parâmetros e inferência**: estimação das CPTs e consultas sob diferentes evidências;
    6. **Explicação de uma predição**: cobertor de Markov, caminhos, sensibilidade e contrafactuais.

    Tabelas e figuras usadas no relatório são gravadas em `docs/results/`.
    """)


@app.cell
def _(mo):
    RESULTADOS = mo.notebook_dir() / "docs" / "results"
    SEMENTE = 0
    DISCIPLINA = "por"
    VARIAVEIS_DE_INTERESSE = ("goout", "freetime", "Dalc", "Walc", "G3")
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
    ## 1. Domínio e dados

    O conjunto *Student Performance* (Cortez e Silva, 2008) reúne informações
    de alunos do ensino secundário de duas escolas portuguesas, Gabriel Pereira
    e Mousinho da Silveira, coletadas em 2005–2006 por questionários e registros
    escolares. Ele está no UCI *Machine Learning Repository* e foi redistribuído
    no Kaggle como
    [*Student Alcohol Consumption*](https://www.kaggle.com/datasets/uciml/student-alcohol-consumption).
    Cada linha é um aluno, descrito por sua situação familiar, sua vida escolar,
    seus hábitos (inclusive o consumo de álcool em dias úteis e no fim de semana)
    e suas notas nos três períodos do ano. Há um arquivo por disciplina; usamos
    o de **português**, que tem mais alunos (649, contra 395 em matemática), o
    que torna o aprendizado da rede mais confiável.
    """)


@app.cell
def _(DISCIPLINA, dados):
    preprocessamento = dados.preprocessar(DISCIPLINA)
    original = preprocessamento.original
    original.head()
    return original, preprocessamento


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ### Variáveis

    As 33 variáveis são de quatro tipos: **binárias** (sim/não ou duas
    categorias, como `sex` e `higher`), **nominais** (categorias sem ordem, como
    a profissão da mãe, `Mjob`), **ordinais** (escalas curtas com ordem, como o
    consumo de álcool no fim de semana, `Walc`, de 1 a 5) e **numéricas** (idade,
    número de faltas e as três notas, de 0 a 20). O tipo define o tratamento no
    pré-processamento: só as numéricas precisam ser discretizadas.

    Para facilitar a leitura, agrupamos as variáveis em cinco temas:
    demográfico, familiar, escolar, social e saúde, e notas. O agrupamento é uma
    proposta nossa, inspirada na descrição dos autores, e não faz parte do
    conjunto. Ele organiza a tabela abaixo e colore os nós das redes, mas não é
    usado pelos algoritmos de aprendizado.
    """)


@app.cell
def _(dados, original, pd):
    def _valores(v):
        if dados.tipo(v, original) in ("numérica", "ordinal"):
            return f"{original[v].min()}–{original[v].max()}"
        return ", ".join(sorted(map(str, original[v].unique())))

    _grupo = {_v: _g for _g, _vs in dados.GRUPOS.items() for _v in _vs}
    tabela_variaveis = pd.DataFrame(
        [
            {
                "variavel": _v,
                "grupo": _grupo[_v],
                "tipo": dados.tipo(_v, original),
                "descricao": dados.DESCRICOES[_v],
                "valores": _valores(_v),
            }
            for _vs in dados.GRUPOS.values()
            for _v in _vs
        ]
    )
    tabela_variaveis
    return (tabela_variaveis,)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ### Pergunta de interesse

    > **Sair com amigos e ter tempo livre se relacionam com a nota final
    > diretamente, ou apenas por meio do consumo de álcool?**

    É plausível que alunos que saem mais (`goout`) e têm mais tempo livre
    (`freetime`) bebam mais (`Dalc`, `Walc`), e que o álcool prejudique o
    desempenho (`G3`). Mas a vida social também pode afetar a nota por outros
    caminhos, como menos tempo de estudo. A rede bayesiana permite separar
    essas hipóteses. Em termos de consultas:

    1. como $P(G3 \mid goout)$ muda entre quem sai pouco e quem sai muito?
    2. essa diferença desaparece quando o consumo de álcool também é
       conhecido, isto é, $P(G3 \mid goout, Dalc, Walc) \approx P(G3 \mid Dalc, Walc)$?

    Se desaparecer, o álcool *media* a relação: na rede, `G3` fica separado de
    `goout` e `freetime` quando `Dalc` e `Walc` são observados. Se não
    desaparecer, há outros caminhos entre vida social e desempenho, que a
    estrutura aprendida deve revelar. As consultas são respondidas depois de
    estimar os parâmetros da rede.
    """)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## 2. Pré-processamento

    O pré-processamento (`tp3.dados.preprocessar`) tem quatro etapas: seleção
    de variáveis, verificação de valores faltantes, discretização das variáveis
    numéricas e codificação de todas as variáveis como categorias.

    ### Seleção de variáveis

    Removemos as notas do 1º e do 2º períodos (`G1` e `G2`). Elas são quase
    cópias da nota final (correlação abaixo): com elas na rede, `G3` seria
    explicada quase só pelas notas anteriores, e o efeito do consumo de álcool,
    da família e dos hábitos de estudo ficaria escondido. Sem elas, a rede passa
    a responder como o perfil do aluno se relaciona com o desempenho final.
    Cortez e Silva (2008) avaliam essa mesma configuração.
    """)


@app.cell(hide_code=True)
def _(dados, mo, original, preprocessamento):
    _rho = original[["G1", "G2", "G3"]].corr(method="spearman")["G3"]

    def _fmt(r):
        return f"{r:.2f}".replace(".", ",")

    mo.md(f"""
    Correlação de Spearman com `G3`: `G1` {_fmt(_rho["G1"])}, `G2` {_fmt(_rho["G2"])}.
    Removidas: {", ".join(f"`{_v}`" for _v in dados.REMOVIDAS)}; restam
    {preprocessamento.selecionado.shape[1]} variáveis.
    """)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ### Valores faltantes

    O conjunto não tem valores faltantes, então não é preciso imputar valores
    nem descartar alunos. A função de pré-processamento interrompe a execução se
    encontrar algum, para que uma versão diferente dos dados não passe
    despercebida.

    ### Discretização

    As variáveis numéricas restantes (`age`, `absences` e `G3`) são divididas
    em três faixas por quantis: `baixo`, `medio` e `alto`, cada uma com cerca de
    um terço dos alunos. Faixas de mesma frequência evitam estados com poucos
    alunos, que gerariam probabilidades mal estimadas, e não dependem de
    limiares escolhidos à mão.

    Os valores são inteiros e há muitos empates: mais de um terço dos alunos
    têm zero faltas, e o primeiro tercil de `absences` cairia no meio desse
    bloco. Para não separar alunos com o mesmo valor em faixas diferentes, os
    cortes ficam sempre entre valores distintos; entre as divisões possíveis,
    escolhemos a de frequências mais próximas de $n/3$. A tabela mostra os
    intervalos e o número de alunos em cada faixa, e os gráficos mostram as
    distribuições com os cortes tracejados.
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
            for _v in preprocessamento.cortes
        ]
    )
    tabela_discretizacao
    return discreto, tabela_discretizacao


@app.cell
def _(original, plt, preprocessamento):
    _variaveis = list(preprocessamento.cortes)
    figura_discretizacao, _eixos = plt.subplots(1, len(_variaveis), figsize=(10, 2.8))
    for _ax, _v in zip(_eixos, _variaveis, strict=True):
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
def _(mo):
    mo.md(r"""
    ### Codificação

    Todas as variáveis são convertidas em categorias, o formato que o pgmpy usa
    para variáveis discretas. Binárias e nominais ficam sem ordem; ordinais e
    faixas ficam ordenadas (1 < 2 < … e baixo < medio < alto), o que deixa
    tabelas e gráficos mais legíveis, embora os algoritmos tratem os estados
    apenas como rótulos.

    Ordinais e nominais mantêm os níveis originais, e alguns deles são raros
    (lista abaixo). Esses estados terão probabilidades estimadas com poucos
    dados; se as tabelas da rede ficarem instáveis, uma alternativa é agrupá-los
    com o nível vizinho (por exemplo, `Dalc` 4 e 5).
    """)


@app.cell(hide_code=True)
def _(discreto, mo):
    _limite = 0.05 * len(discreto)
    _raros = [
        f"`{_v}` = {_nivel} ({_n})"
        for _v in discreto.columns
        for _nivel, _n in discreto[_v].value_counts().items()
        if _n < _limite
    ]
    mo.md(f"Níveis com menos de 5% dos alunos: {', '.join(_raros)}.")


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## 3. Estrutura elicitada

    A rede parcial representa hipóteses de dependência definidas
    independentemente dos resultados do aprendizado estrutural. Uma
    interpretação causal exigiria evidências adicionais.

    Para comparar a rede elicitada com uma estrutura aprendida, considere
    somente pares entre as dez variáveis da elicitação. Distinga as arestas
    esperadas recuperadas na mesma direção, as recuperadas na direção
    oposta, as recuperadas sem orientação, as esperadas ausentes e as
    adicionais encontradas pelo algoritmo. A ausência de uma aresta na
    elicitação parcial é insuficiente para inferir uma hipótese de independência.
    """)


@app.cell(hide_code=True)
def exibir_rede_elicitada(elicitacao, grafico, mo):
    rede_elicitada = elicitacao.rede_elicitada()
    posicoes_elicitada = {
        "goout": (-2.0, 0.0),
        "studytime": (0.0, 0.0),
        "absences": (2.2, 0.0),
        "Dalc": (-0.35, 1.75),
        "Walc": (-0.35, -1.75),
        "freetime": (-1.05, 0.5),
        "higher": (-0.75, -0.48),
        "Medu": (-0.78, -0.94),
        "G3": (1.12, -0.53),
        "failures": (0.52, -0.94),
    }
    figura_elicitada = grafico.figura_rede(
        rede_elicitada, "Estrutura elicitada", posicoes_elicitada
    )
    mo.vstack(
        [
            mo.md(
                f"{len(rede_elicitada.nos)} variáveis e "
                f"{len(rede_elicitada.dirigidas)} arestas dirigidas."
            ),
            figura_elicitada,
        ]
    )
    return figura_elicitada, posicoes_elicitada, rede_elicitada


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## 4. Aprendizado de estrutura

    A estrutura da rede (quais variáveis dependem diretamente de quais) é
    aprendida dos dados por dois algoritmos de famílias diferentes:

    - **Hill-Climbing com BIC** (baseado em score): parte do grafo vazio e, a
      cada passo, adiciona, remove ou inverte a aresta que mais aumenta o BIC,
      até nenhuma mudança melhorar. O BIC premia o ajuste aos dados e penaliza o
      número de parâmetros, o que evita redes densas demais. Uma lista tabu
      impede desfazer mudanças recentes.
    - **PC** (baseado em restrições): parte do grafo completo e remove a aresta
      entre duas variáveis quando um teste qui-quadrado indica que elas são
      independentes dado algum conjunto de outras variáveis ($\alpha = 0{,}01$).
      Depois, orienta as arestas que os dados permitem; as demais ficam sem
      orientação (tracejadas), porque mais de uma direção explica os dados
      igualmente bem.

    Os nós são coloridos pelo grupo da variável e ocupam as mesmas posições nas
    figuras das redes aprendidas, para facilitar a comparação.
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


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    A tabela abaixo resume cada rede: número de arestas orientadas e não
    orientadas e o BIC nos dados (quanto maior, melhor). Para calcular o BIC da
    rede do PC, as arestas sem orientação recebem uma direção qualquer que não
    crie ciclos; como essa escolha pode mudar o score, o valor do PC é
    aproximado.
    """)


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

    Cada aresta de uma rede é classificada em relação à outra: presente nas
    duas com a mesma direção, com direção oposta, sem orientação em uma delas,
    ou exclusiva de uma rede. A *structural Hamming distance* (SHD) soma as
    arestas exclusivas e as de orientação diferente: é o número de edições para
    transformar uma rede na outra. Na figura, as cores indicam essa
    classificação.

    Como a estrutura elicitada cobre apenas 10 das 31 variáveis, a comparação
    com Hill-Climbing e PC é feita sobre o **subgrafo induzido** por essas 10
    variáveis em cada rede aprendida.
    """)


@app.cell
def _(estrutura, grafico, posicoes, posicoes_elicitada, rede_elicitada, rede_hc, rede_pc):
    rede_hc_elicitada = rede_hc.subgrafo(rede_elicitada.nos)
    rede_pc_elicitada = rede_pc.subgrafo(rede_elicitada.nos)

    comparacao_elicitada_hc = estrutura.comparar(rede_elicitada, rede_hc_elicitada)
    comparacao_elicitada_pc = estrutura.comparar(rede_elicitada, rede_pc_elicitada)
    comparacao_hc_pc = estrutura.comparar(rede_hc, rede_pc)

    figura_comparacao_elicitada_hc = grafico.figura_comparacao(
        rede_elicitada,
        rede_hc_elicitada,
        "Estrutura elicitada",
        "Hill-Climbing (subgrafo)",
        comparacao_elicitada_hc,
        posicoes_elicitada,
    )
    figura_comparacao_elicitada_pc = grafico.figura_comparacao(
        rede_elicitada,
        rede_pc_elicitada,
        "Estrutura elicitada",
        "PC (subgrafo)",
        comparacao_elicitada_pc,
        posicoes_elicitada,
    )
    figura_comparacao_hc_pc = grafico.figura_comparacao(
        rede_hc, rede_pc, "Hill-Climbing (BIC)", "PC (qui-quadrado)", comparacao_hc_pc, posicoes
    )
    return (
        comparacao_elicitada_hc,
        comparacao_elicitada_pc,
        comparacao_hc_pc,
        figura_comparacao_elicitada_hc,
        figura_comparacao_elicitada_pc,
        figura_comparacao_hc_pc,
        rede_hc_elicitada,
        rede_pc_elicitada,
    )


@app.cell
def _(
    figura_comparacao_elicitada_hc,
    figura_comparacao_elicitada_pc,
    figura_comparacao_hc_pc,
    mo,
):
    mo.ui.tabs(
        {
            "Elicitada x Hill-Climbing": figura_comparacao_elicitada_hc,
            "Elicitada x PC": figura_comparacao_elicitada_pc,
            "Hill-Climbing x PC": figura_comparacao_hc_pc,
        }
    )


@app.cell
def _(comparacao_elicitada_hc, comparacao_elicitada_pc, comparacao_hc_pc, pd):
    tabela_comparacao = pd.DataFrame(
        [
            {"par": "Elicitada x HC (10 vars.)", **comparacao_elicitada_hc.resumo()},
            {"par": "Elicitada x PC (10 vars.)", **comparacao_elicitada_pc.resumo()},
            {"par": "HC x PC (31 vars.)", **comparacao_hc_pc.resumo()},
        ]
    )
    tabela_comparacao
    return (tabela_comparacao,)


@app.cell(hide_code=True)
def _(
    comparacao_elicitada_hc,
    comparacao_elicitada_pc,
    mo,
    rede_hc_elicitada,
    rede_pc_elicitada,
):
    def _dirigidas(arestas):
        return ", ".join(f"`{u} -> {v}`" for u, v in sorted(arestas)) or "--"

    def _pares(pares, grafo=None):
        itens = []
        for par in sorted(tuple(sorted(p)) for p in pares):
            u, v = par
            if grafo is not None and (u, v) in grafo.dirigidas:
                itens.append(f"`{u} -> {v}`")
            elif grafo is not None and (v, u) in grafo.dirigidas:
                itens.append(f"`{v} -> {u}`")
            else:
                itens.append(f"`{u} -- {v}`")
        return ", ".join(itens) or "--"

    def _bloco(titulo, comp, subgrafo):
        return (
            f"**{titulo}**\n\n"
            f"- Mesma direção: {_dirigidas(comp.mesma_direcao)}\n"
            f"- Direção oposta (orientação elicitada): {_dirigidas(comp.direcao_oposta)}\n"
            f"- Sem orientação no algoritmo: {_pares(comp.sem_orientacao)}\n"
            f"- Só na elicitada (ausentes no algoritmo): {_pares(comp.so_a)}\n"
            f"- Adicionais no algoritmo: {_pares(comp.so_b, subgrafo)}"
        )

    mo.md(
        _bloco("Elicitada x Hill-Climbing", comparacao_elicitada_hc, rede_hc_elicitada)
        + "\n\n"
        + _bloco("Elicitada x PC", comparacao_elicitada_pc, rede_pc_elicitada)
    )


@app.cell(hide_code=True)
def _(VARIAVEIS_DE_INTERESSE, mo):
    mo.md(f"""
    O **cobertor de Markov** de uma variável é formado por seus pais, seus
    filhos e os outros pais de seus filhos. Conhecidas essas variáveis, as demais
    não trazem informação adicional sobre ela; é, portanto, o conjunto que a rede
    usa para prevê-la. A tabela mostra o cobertor das variáveis de interesse
    ({", ".join(f"`{_v}`" for _v in VARIAVEIS_DE_INTERESSE)}) em cada rede.
    """)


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

    Para saber quanto cada aresta depende da amostra, repetimos o aprendizado
    em 100 reamostragens *bootstrap* (sorteios de 649 alunos com reposição) e
    contamos em quantas a aresta aparece e com qual orientação. Arestas
    frequentes são sustentadas pelos dados; arestas raras podem ser ruído.
    Arestas frequentes, mas com orientação dividida, indicam que a direção não
    é identificável: estruturas diferentes explicam os dados igualmente bem.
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
    ## 5. Parâmetros e inferência

    Para parametrizar a rede e realizar inferência exata, adotamos a estrutura
    aprendida pelo **Hill-Climbing (BIC)**, por já produzir um DAG completo e
    atingir maior score BIC nos dados.

    ### Estimação das CPTs

    Comparamos a **estimação por máxima verossimilhança (MLE)** com a
    **estimação bayesiana com prior BDeu** ($N_{\text{eq}} = 10$). Como algumas
    variáveis têm níveis raros, o MLE gera probabilidades exatamente nulas para
    combinações não observadas na amostra; o prior BDeu suaviza essas células
    mantendo todas as distribuições estritamente positivas.
    """)


@app.cell
def _(discreto, inferencia, pd, rede_hc):
    modelo_hc = inferencia.ajustar_parametros(
        rede_hc, discreto, metodo="bayesiano", prior="BDeu", tamanho_amostra_equivalente=10
    )
    modelo_hc_mle = inferencia.ajustar_parametros(rede_hc, discreto, metodo="mle")

    _res_bay = inferencia.resumo_cpts(modelo_hc)
    _res_mle = inferencia.resumo_cpts(modelo_hc_mle)
    tabela_estimacao = pd.DataFrame(
        [
            {
                "estimador": "Máxima verossimilhança (MLE)",
                "parametros": int(_res_mle["parametros"].sum()),
                "zeros": int(_res_mle["zeros"].sum()),
                "variaveis_com_zero": int((_res_mle["zeros"] > 0).sum()),
                "min_prob": float(_res_mle["min_prob"].min()),
            },
            {
                "estimador": "Bayesiano (BDeu, Neq=10)",
                "parametros": int(_res_bay["parametros"].sum()),
                "zeros": int(_res_bay["zeros"].sum()),
                "variaveis_com_zero": int((_res_bay["zeros"] > 0).sum()),
                "min_prob": float(_res_bay["min_prob"].min()),
            },
        ]
    )
    tabela_estimacao
    return modelo_hc, modelo_hc_mle, tabela_estimacao


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ### Pergunta de interesse: vida social, álcool e nota final

    Verificamos primeiro se há algum caminho ativo entre `{goout, freetime,
    Dalc, Walc}` e `G3` na estrutura aprendida. Em seguida, comparamos a
    inferência na rede com as frequências empíricas nos dados para entender
    por que os algoritmos não incluíram essas ligações no grafo.
    """)


@app.cell(hide_code=True)
def _(discreto, inferencia, mo, rede_hc, rede_pc):
    _sep_hc = inferencia.sao_d_separados(rede_hc, "G3", ["goout", "freetime", "Dalc", "Walc"])
    _sep_pc = inferencia.sao_d_separados(rede_pc, "G3", ["goout", "freetime", "Dalc", "Walc"])
    tabela_empirica_goout = inferencia.distribuicao_empirica(discreto, "G3", "goout")
    tabela_empirica_walc = inferencia.distribuicao_empirica(discreto, "G3", "Walc")

    mo.vstack(
        [
            mo.md(
                f"d-separação estrutural `G3 _|_ {{goout, freetime, Dalc, Walc}}`: "
                f"**Hill-Climbing = `{_sep_hc}`**, **PC = `{_sep_pc}`**."
            ),
            mo.ui.tabs(
                {
                    "Empírica P(G3 | goout)": tabela_empirica_goout.round(3),
                    "Empírica P(G3 | Walc)": tabela_empirica_walc.round(3),
                }
            ),
        ]
    )
    return tabela_empirica_goout, tabela_empirica_walc


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ### Consultas de inferência exata sobre `G3`

    Usando eliminação de variáveis sobre o modelo bayesiano (`modelo_hc`),
    avaliamos como $P(G3 \mid E)$ responde a: (i) evidências de vida social e
    álcool (invariantes pela d-separação); (ii) evidências diretas do cobertor
    de Markov (`school`, `higher`, `failures`, `schoolsup`); (iii) evidência
    indireta (`Medu = 4`) antes e depois de bloquear o caminho com `school`; e
    (iv) perfis combinados protetor e de risco.
    """)


@app.cell
def _(grafico, inferencia, modelo_hc):
    _cenarios_g3 = {
        "Marginal (sem evidência)": {},
        "goout = 5, Dalc = 5, Walc = 5": {"goout": 5, "Dalc": 5, "Walc": 5},
        "Medu = 4 (indireto via school)": {"Medu": 4},
        "school = GP": {"school": "GP"},
        "Medu = 4, school = GP (bloqueado)": {"Medu": 4, "school": "GP"},
        "school = MS": {"school": "MS"},
        "schoolsup = yes": {"schoolsup": "yes"},
        "higher = yes": {"higher": "yes"},
        "higher = no": {"higher": "no"},
        "failures = 0": {"failures": 0},
        "failures = 1": {"failures": 1},
        "Perfil protetor (GP, higher=yes, failures=0)": {
            "school": "GP",
            "higher": "yes",
            "failures": 0,
        },
        "Perfil de risco (MS, higher=no, failures=1)": {
            "school": "MS",
            "higher": "no",
            "failures": 1,
        },
    }
    tabela_inferencia_g3 = inferencia.consultar_cenarios(modelo_hc, "G3", _cenarios_g3)
    figura_inferencia_g3 = grafico.figura_barras_probabilidades(
        tabela_inferencia_g3,
        "cenario",
        ("baixo", "medio", "alto"),
        "Distribuição posterior P(G3 | evidência) na rede Hill-Climbing (BDeu)",
    )
    figura_inferencia_g3
    return figura_inferencia_g3, tabela_inferencia_g3


@app.cell
def _(tabela_inferencia_g3):
    tabela_inferencia_g3.round(3)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ### Inferência diagnóstica e intercausal

    Também exploramos consultas na direção reversa (dado o desempenho `G3`,
    como se atualizam `school`, `higher` e `failures`) e o efeito de
    *explaining away* no colisor `school -> address <- internet`.
    """)


@app.cell
def _(inferencia, modelo_hc, pd):
    _p_school = inferencia.consultar_cenarios(
        modelo_hc,
        "school",
        {
            "Marginal": {},
            "G3 = baixo": {"G3": "baixo"},
            "G3 = alto": {"G3": "alto"},
            "address = R": {"address": "R"},
            "address = R, internet = no": {"address": "R", "internet": "no"},
            "address = R, internet = yes": {"address": "R", "internet": "yes"},
        },
    )
    _p_higher = inferencia.consultar_cenarios(
        modelo_hc,
        "higher",
        {"Marginal": {}, "G3 = baixo": {"G3": "baixo"}, "G3 = alto": {"G3": "alto"}},
    )
    _p_failures = inferencia.consultar_cenarios(
        modelo_hc,
        "failures",
        {"Marginal": {}, "G3 = baixo": {"G3": "baixo"}, "G3 = alto": {"G3": "alto"}},
    )
    tabela_inferencia_diagnostica = pd.DataFrame(
        [
            {
                "consulta": "P(school = MS | E)",
                "evidencia": _row["cenario"],
                "probabilidade": float(_row["MS"]),
            }
            for _, _row in _p_school.iterrows()
        ]
        + [
            {
                "consulta": "P(higher = yes | E)",
                "evidencia": _row["cenario"],
                "probabilidade": float(_row["yes"]),
            }
            for _, _row in _p_higher.iterrows()
        ]
        + [
            {
                "consulta": "P(failures = 0 | E)",
                "evidencia": _row["cenario"],
                "probabilidade": float(_row[0]),
            }
            for _, _row in _p_failures.iterrows()
        ]
    )
    tabela_inferencia_diagnostica.round(3)
    return (tabela_inferencia_diagnostica,)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## 6. Explicação de uma predição

    Selecionamos um caso real da base — o **aluno #164** (nota final original
    10/20, faixa `G3 = baixo`) — porque seu perfil combina fatores em direções
    opostas dentro do cobertor de Markov (`failures = 1`, `school = GP`,
    `higher = yes`, `schoolsup = no`) além de hábitos extremos fora do cobertor
    (`Walc = 5`, `goout = 4`, `studytime = 1`).
    """)


@app.cell
def _(discreto, explicabilidade, grafico, inferencia, modelo_hc, rede_hc):
    _idx_aluno = 164
    _linha = discreto.loc[_idx_aluno]
    evidencia_caso = {col: _linha[col] for col in discreto.columns if col != "G3"}
    _vars_foco = [
        "failures",
        "school",
        "higher",
        "schoolsup",
        "Medu",
        "address",
        "reason",
        "Walc",
        "goout",
        "studytime",
    ]

    suficiencia_caso = explicabilidade.verificar_suficiencia_cobertor(
        rede_hc, modelo_hc, "G3", evidencia_caso
    )
    tabela_caminhos_caso = explicabilidade.classificar_caminhos(
        rede_hc, "G3", evidencia_caso, variaveis=_vars_foco
    )
    tabela_sensibilidade_caso = explicabilidade.sensibilidade_ablacao(
        modelo_hc, "G3", "baixo", evidencia_caso, variaveis=_vars_foco
    )
    tabela_contrafactuais_caso = explicabilidade.contrafactuais(
        modelo_hc,
        "G3",
        "baixo",
        evidencia_caso,
        alteracoes=[
            ("failures: 1 -> 0", "failures", 0),
            ("school: GP -> MS", "school", "MS"),
            ("higher: yes -> no", "higher", "no"),
            ("schoolsup: no -> yes", "schoolsup", "yes"),
            ("Walc: 5 -> 1", "Walc", 1),
        ],
    )
    explicacao_natural_caso = explicabilidade.explicar_em_linguagem_natural(
        f"o aluno #{_idx_aluno}",
        "G3",
        "baixo",
        inferencia.consultar(modelo_hc, "G3"),
        suficiencia_caso["dist_completa"],
        suficiencia_caso,
        tabela_sensibilidade_caso,
        tabela_caminhos_caso,
        tabela_contrafactuais_caso,
    )
    figura_sensibilidade_caso = grafico.figura_sensibilidade(
        tabela_sensibilidade_caso,
        f"Sensibilidade por ablação — Aluno #{_idx_aluno} (P(G3 = baixo | E) = "
        f"{100 * suficiencia_caso['dist_completa']['baixo']:.1f}%)",
    )
    return (
        evidencia_caso,
        explicacao_natural_caso,
        figura_sensibilidade_caso,
        suficiencia_caso,
        tabela_caminhos_caso,
        tabela_contrafactuais_caso,
        tabela_sensibilidade_caso,
    )


@app.cell(hide_code=True)
def _(
    explicacao_natural_caso,
    figura_sensibilidade_caso,
    mo,
    tabela_caminhos_caso,
    tabela_contrafactuais_caso,
    tabela_sensibilidade_caso,
):
    mo.vstack(
        [
            mo.callout(mo.md(explicacao_natural_caso), kind="info"),
            figura_sensibilidade_caso,
            mo.ui.tabs(
                {
                    "Sensibilidade (ablação)": tabela_sensibilidade_caso.round(4),
                    "Caminhos e d-separação": tabela_caminhos_caso,
                    "Contrafactuais vs. do()": tabela_contrafactuais_caso.round(4),
                }
            ),
        ]
    )


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Exportação para o relatório

    As tabelas (linhas LaTeX, `tab-*.tex`) e figuras (`*.png`) incluídas no
    relatório são gravadas em `docs/results/`. Os arquivos gerados:
    """)


@app.cell
def _(
    RESULTADOS,
    estabilidade_hc,
    estabilidade_pc,
    figura_comparacao_elicitada_hc,
    figura_comparacao_elicitada_pc,
    figura_comparacao_hc_pc,
    figura_discretizacao,
    figura_elicitada,
    figura_hc,
    figura_inferencia_g3,
    figura_pc,
    figura_sensibilidade_caso,
    mo,
    relatorio,
    tabela_caminhos_caso,
    tabela_cobertores,
    tabela_comparacao,
    tabela_contrafactuais_caso,
    tabela_discretizacao,
    tabela_empirica_walc,
    tabela_estimacao,
    tabela_inferencia_diagnostica,
    tabela_inferencia_g3,
    tabela_scores,
    tabela_sensibilidade_caso,
    tabela_variaveis,
):
    def _pct(x):
        return f"{100 * x:.0f}\\%"

    def _pct1(x):
        return f"{100 * x:.1f}\\%"

    def _pp1(x):
        return f"{100 * x:+.1f} p.p."

    def _sem_escape(x):
        return str(x)

    def _estabilidade(tabela):
        _t = tabela[tabela["frequencia"] >= 0.3].copy()
        _t.insert(0, "aresta", _t["u"] + " -- " + _t["v"])
        return _t.drop(columns=["u", "v"])

    _orientacoes = {c: _pct for c in ["frequencia", "u->v", "v->u", "u-v"]}
    _faixas_g3 = {c: _pct1 for c in ["baixo", "medio", "alto"]}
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
            tabela_estimacao,
            RESULTADOS / "tab-estimacao.tex",
            {"min_prob": lambda x: f"{x:.4f}"},
        ),
        relatorio.salvar_tabela(
            tabela_empirica_walc, RESULTADOS / "tab-empirica-walc.tex", _faixas_g3
        ),
        relatorio.salvar_tabela(
            tabela_inferencia_g3, RESULTADOS / "tab-inferencia-g3.tex", _faixas_g3
        ),
        relatorio.salvar_tabela(
            tabela_inferencia_diagnostica,
            RESULTADOS / "tab-inferencia-diagnostica.tex",
            {"probabilidade": _pct1},
        ),
        relatorio.salvar_tabela(
            tabela_sensibilidade_caso[
                ["variavel", "valor", "prob_isolada", "delta_isolado", "prob_sem", "delta_ablacao"]
            ],
            RESULTADOS / "tab-sensibilidade-caso.tex",
            {
                "prob_isolada": _pct1,
                "delta_isolado": _pp1,
                "prob_sem": _pct1,
                "delta_ablacao": _pp1,
            },
        ),
        relatorio.salvar_tabela(tabela_caminhos_caso, RESULTADOS / "tab-caminhos-caso.tex"),
        relatorio.salvar_tabela(
            tabela_contrafactuais_caso,
            RESULTADOS / "tab-contrafactuais-caso.tex",
            {
                "prob_obs": _pct1,
                "delta_obs": _pp1,
                "prob_do": _pct1,
                "delta_do": _pp1,
            },
        ),
        relatorio.salvar_tabela(
            _estabilidade(estabilidade_hc), RESULTADOS / "tab-estabilidade-hc.tex", _orientacoes
        ),
        relatorio.salvar_tabela(
            _estabilidade(estabilidade_pc), RESULTADOS / "tab-estabilidade-pc.tex", _orientacoes
        ),
        relatorio.salvar_figura(figura_discretizacao, RESULTADOS / "discretizacao.png"),
        relatorio.salvar_figura(figura_elicitada, RESULTADOS / "rede-elicitada.png"),
        relatorio.salvar_figura(figura_hc, RESULTADOS / "rede-hc.png"),
        relatorio.salvar_figura(figura_pc, RESULTADOS / "rede-pc.png"),
        relatorio.salvar_figura(
            figura_comparacao_elicitada_hc, RESULTADOS / "comparacao-elicitada-hc.png"
        ),
        relatorio.salvar_figura(
            figura_comparacao_elicitada_pc, RESULTADOS / "comparacao-elicitada-pc.png"
        ),
        relatorio.salvar_figura(figura_comparacao_hc_pc, RESULTADOS / "comparacao-hc-pc.png"),
        relatorio.salvar_figura(figura_inferencia_g3, RESULTADOS / "inferencia-g3.png"),
        relatorio.salvar_figura(
            figura_sensibilidade_caso, RESULTADOS / "sensibilidade-caso.png"
        ),
    ]
    mo.md("\n".join(f"- `{a.relative_to(RESULTADOS.parent.parent)}`" for a in _arquivos))


if __name__ == "__main__":
    app.run()

"""Estimação de parâmetros (CPTs) e inferência exata em redes bayesianas."""

import warnings
from collections.abc import Iterable, Mapping
from typing import Any

import networkx as nx
import numpy as np
import pandas as pd

from tp3.estrutura import Grafo

with warnings.catch_warnings():
    warnings.simplefilter("ignore", FutureWarning)
    from pgmpy.estimators import BayesianEstimator, MaximumLikelihoodEstimator
    from pgmpy.inference import VariableElimination
    from pgmpy.models import DiscreteBayesianNetwork


def _estados_por_variavel(dados: pd.DataFrame, nos: Iterable[str]) -> dict[str, list[Any]]:
    """Lista ordenada de estados de cada variável em ``nos`` extraída de ``dados``."""
    estados: dict[str, list[Any]] = {}
    for coluna in sorted(nos):
        serie = dados[coluna]
        if isinstance(serie.dtype, pd.CategoricalDtype):
            estados[coluna] = list(serie.cat.categories)
        else:
            estados[coluna] = sorted(serie.dropna().unique().tolist())
    return estados


def ajustar_parametros(
    grafo: Grafo,
    dados: pd.DataFrame,
    metodo: str = "bayesiano",
    prior: str = "BDeu",
    tamanho_amostra_equivalente: int = 10,
) -> DiscreteBayesianNetwork:
    """Ajusta as tabelas de probabilidade condicional (CPTs) de ``grafo`` sobre ``dados``.

    ``metodo`` pode ser ``"bayesiano"`` (``BayesianEstimator`` com ``prior`` e
    ``tamanho_amostra_equivalente``) ou ``"mle"`` (``MaximumLikelihoodEstimator``).
    """
    if metodo not in ("bayesiano", "mle"):
        raise ValueError(f"método desconhecido: {metodo!r} (use 'bayesiano' ou 'mle')")

    dag = grafo.para_dag()
    modelo = DiscreteBayesianNetwork()
    modelo.add_nodes_from(sorted(dag.nodes()))
    modelo.add_edges_from(sorted(dag.edges()))

    estados = _estados_por_variavel(dados, modelo.nodes())
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        if metodo == "bayesiano":
            cpds = BayesianEstimator(modelo, dados, state_names=estados).get_parameters(
                prior_type=prior,
                equivalent_sample_size=tamanho_amostra_equivalente,
            )
        else:
            cpds = MaximumLikelihoodEstimator(modelo, dados, state_names=estados).get_parameters()
    modelo.add_cpds(*cpds)
    modelo.check_model()
    return modelo


def resumo_cpts(modelo: DiscreteBayesianNetwork) -> pd.DataFrame:
    """Resumo quantitativo das CPTs estimadas: pais, parâmetros livres, zeros e menor prob."""
    linhas = []
    for variavel in sorted(modelo.nodes()):
        cpd = modelo.get_cpds(variavel)
        pais = list(cpd.variables[1:])
        valores = np.asarray(cpd.values, dtype=float)
        card_var = int(cpd.variable_card)
        card_pais = int(np.prod(cpd.cardinality[1:])) if pais else 1
        linhas.append(
            {
                "variavel": variavel,
                "pais": ", ".join(pais) if pais else "--",
                "estados": card_var,
                "parametros": (card_var - 1) * card_pais,
                "zeros": int(np.sum(valores == 0.0)),
                "min_prob": float(np.min(valores)),
            }
        )
    return pd.DataFrame(linhas)


def tabela_cpt(modelo: DiscreteBayesianNetwork, variavel: str) -> pd.DataFrame:
    """Extrai a CPT de ``variavel`` como DataFrame com linhas = configurações dos pais."""
    cpd = modelo.get_cpds(variavel)
    estados_var = list(cpd.state_names[variavel])
    pais = list(cpd.variables[1:])
    valores = np.asarray(cpd.values, dtype=float)

    if not pais:
        return pd.DataFrame([dict(zip(estados_var, valores, strict=True))])

    estados_pais = [list(cpd.state_names[p]) for p in pais]
    indice = pd.MultiIndex.from_product(estados_pais, names=pais)
    matriz = valores.reshape(len(estados_var), -1).T
    return pd.DataFrame(matriz, index=indice, columns=estados_var).reset_index()


def consultar(
    modelo: DiscreteBayesianNetwork,
    variavel: str,
    evidencia: Mapping[str, Any] | None = None,
) -> pd.Series:
    """Inferência exata de ``P(variavel | evidencia)`` por eliminação de variáveis."""
    ev = dict(evidencia) if evidencia else None
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        motor = VariableElimination(modelo)
        fator = motor.query(variables=[variavel], evidence=ev, show_progress=False)
    estados = list(fator.state_names[variavel])
    return pd.Series(np.asarray(fator.values, dtype=float), index=estados, name=variavel)


def consultar_cenarios(
    modelo: DiscreteBayesianNetwork,
    variavel: str,
    cenarios: Mapping[str, Mapping[str, Any]],
) -> pd.DataFrame:
    """Avalia ``P(variavel | evidencia)`` para cada cenário nomeado em ``cenarios``."""
    linhas = []
    for nome, evidencia in cenarios.items():
        dist = consultar(modelo, variavel, evidencia)
        linhas.append({"cenario": nome, **dist.to_dict()})
    return pd.DataFrame(linhas)


def distribuicao_empirica(
    dados: pd.DataFrame,
    variavel: str,
    condicionante: str,
) -> pd.DataFrame:
    """Frequência condicional empírica ``P_emp(variavel | condicionante)`` com contagem ``n``."""
    tabela = pd.crosstab(dados[condicionante], dados[variavel], normalize="index")
    contagens = dados[condicionante].value_counts().reindex(tabela.index)
    resultado = tabela.copy()
    resultado.insert(0, "n", contagens.astype(int))
    return resultado.reset_index()


def sao_d_separados(
    grafo: Grafo,
    x: str | Iterable[str],
    y: str | Iterable[str],
    observado: Iterable[str] = (),
) -> bool:
    """Verifica se ``x`` e ``y`` são d-separados por ``observado`` no DAG de ``grafo``."""
    conj_x = {x} if isinstance(x, str) else set(x)
    conj_y = {y} if isinstance(y, str) else set(y)
    conj_z = set(observado)
    dag = nx.DiGraph()
    dag.add_nodes_from(grafo.nos)
    dag.add_edges_from(grafo.para_dag().edges())
    return bool(nx.is_d_separator(dag, conj_x, conj_y, conj_z))

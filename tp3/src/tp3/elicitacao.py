"""Estrutura parcial elicitada para a base Student Performance."""

import networkx as nx

from tp3.dados import DESCRICOES
from tp3.estrutura import Aresta, Grafo

_VARIAVEIS = (
    "Medu",
    "higher",
    "freetime",
    "goout",
    "Dalc",
    "Walc",
    "studytime",
    "failures",
    "absences",
    "G3",
)

_ARESTAS: tuple[Aresta, ...] = (
    ("Medu", "higher"),
    ("higher", "studytime"),
    ("goout", "Dalc"),
    ("goout", "Walc"),
    ("Dalc", "studytime"),
    ("Walc", "studytime"),
    ("Dalc", "absences"),
    ("Walc", "absences"),
    ("absences", "G3"),
    ("studytime", "G3"),
    ("failures", "G3"),
    ("freetime", "goout"),
    ("freetime", "studytime"),
    ("goout", "studytime"),
)


def rede_elicitada() -> Grafo:
    """Valida e retorna o DAG das hipóteses de dependência elicitadas."""
    variaveis = set(_VARIAVEIS)
    desconhecidas = variaveis - DESCRICOES.keys()
    if desconhecidas:
        raise ValueError(f"Variáveis ausentes dos metadados: {sorted(desconhecidas)}")

    fora_do_escopo = {v for aresta in _ARESTAS for v in aresta} - variaveis
    if fora_do_escopo:
        raise ValueError(f"Arestas com variáveis fora da elicitação: {sorted(fora_do_escopo)}")
    if len(_ARESTAS) != len(set(_ARESTAS)):
        raise ValueError("A estrutura elicitada contém arestas duplicadas")
    if any(origem == destino for origem, destino in _ARESTAS):
        raise ValueError("A estrutura elicitada contém laços")
    if not nx.is_directed_acyclic_graph(nx.DiGraph(_ARESTAS)):
        raise ValueError("A estrutura elicitada contém ciclos dirigidos")

    return Grafo.de_arestas(_ARESTAS, nos=_VARIAVEIS)

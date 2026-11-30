import numpy as np
import pandas as pd
import pytest

from tp3.estrutura import (
    Grafo,
    aprender_hill_climbing,
    aprender_pc,
    cobertor_de_markov,
    comparar,
    estabilidade_bootstrap,
    score_bic,
)


@pytest.fixture(scope="module")
def cadeia() -> pd.DataFrame:
    """a -> b -> c com ruído de 10% em cada passo, e d independente."""
    rng = np.random.default_rng(0)
    n = 2000
    a = rng.integers(0, 3, n)
    b = np.where(rng.random(n) < 0.9, a, rng.integers(0, 3, n))
    c = np.where(rng.random(n) < 0.9, b, rng.integers(0, 3, n))
    d = rng.integers(0, 3, n)
    return pd.DataFrame({"a": a, "b": b, "c": c, "d": d}).astype(str)


def test_comparar_classifica_as_arestas():
    a = Grafo.de_arestas([("x", "y"), ("y", "z"), ("z", "w"), ("p", "q")], [("w", "p")])
    b = Grafo.de_arestas([("x", "y"), ("z", "y"), ("r", "s")], [("z", "w"), ("w", "p")])

    c = comparar(a, b)

    assert c.mesma_direcao == {("x", "y"), ("p", "w")}
    assert c.direcao_oposta == {("y", "z")}
    assert c.sem_orientacao == {frozenset(("z", "w"))}
    assert c.so_a == {frozenset(("p", "q"))}
    assert c.so_b == {frozenset(("r", "s"))}
    assert c.em_comum == 4
    assert c.shd == 4


def test_comparar_grafo_consigo_mesmo():
    g = Grafo.de_arestas([("x", "y"), ("y", "z")], [("z", "w")])
    c = comparar(g, g)
    assert c.shd == 0 and c.em_comum == 3


def test_subgrafo_induzido_filtra_nos_e_arestas():
    g = Grafo.de_arestas([("a", "b"), ("b", "c"), ("c", "d")], [("a", "d"), ("b", "d")])
    sub = g.subgrafo(["a", "b", "d", "inexistente"])

    assert sub.nos == {"a", "b", "d"}
    assert sub.dirigidas == {("a", "b")}
    assert sub.nao_dirigidas == {frozenset(("a", "d")), frozenset(("b", "d"))}


def test_cobertor_de_markov_inclui_coparentes():
    g = Grafo.de_arestas([("p", "x"), ("x", "f"), ("o", "f"), ("f", "n")], [("x", "u")])
    assert cobertor_de_markov(g, "x") == {"p", "f", "o", "u"}


def test_para_dag_orienta_sem_criar_ciclo():
    g = Grafo.de_arestas([("b", "c"), ("c", "a")], [("a", "b")])
    dag = g.para_dag()
    assert set(dag.edges()) == {("b", "c"), ("c", "a"), ("b", "a")}


def test_hill_climbing_recupera_esqueleto_da_cadeia(cadeia):
    g = aprender_hill_climbing(cadeia)
    assert g.esqueleto == {frozenset("ab"), frozenset("bc")}
    assert g.nos == {"a", "b", "c", "d"}


def test_pc_recupera_esqueleto_da_cadeia(cadeia):
    g = aprender_pc(cadeia)
    assert g.esqueleto == {frozenset("ab"), frozenset("bc")}


def test_bic_prefere_a_estrutura_verdadeira(cadeia):
    verdadeira = Grafo.de_arestas([("a", "b"), ("b", "c")], nos="abcd")
    vazia = Grafo.de_arestas([], nos="abcd")
    assert score_bic(cadeia, verdadeira) > score_bic(cadeia, vazia)


def test_estabilidade_bootstrap(cadeia):
    tabela = estabilidade_bootstrap(cadeia, aprender_hill_climbing, n_amostras=5, semente=1)
    estaveis = tabela[tabela["frequencia"] == 1.0]
    assert set(zip(estaveis["u"], estaveis["v"], strict=True)) == {("a", "b"), ("b", "c")}
    orientacoes = tabela[["u->v", "v->u", "u-v"]].sum(axis=1)
    assert np.allclose(orientacoes, tabela["frequencia"])

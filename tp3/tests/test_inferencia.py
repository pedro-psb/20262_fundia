import numpy as np
import pandas as pd
import pytest

from tp3.estrutura import Grafo
from tp3.inferencia import (
    ajustar_parametros,
    consultar,
    consultar_cenarios,
    distribuicao_empirica,
    resumo_cpts,
    sao_d_separados,
    tabela_cpt,
)


@pytest.fixture(scope="module")
def dados_cadeia() -> pd.DataFrame:
    """Cadeia a -> b -> c com ruído baixo, mais variável independente d."""
    rng = np.random.default_rng(42)
    n = 1500
    a = rng.choice(["baixo", "medio", "alto"], size=n)
    b = np.where(rng.random(n) < 0.85, a, rng.choice(["baixo", "medio", "alto"], size=n))
    c = np.where(rng.random(n) < 0.85, b, rng.choice(["baixo", "medio", "alto"], size=n))
    d = rng.choice(["sim", "nao"], size=n)
    ordem = ["baixo", "medio", "alto"]
    return pd.DataFrame(
        {
            "a": pd.Categorical(a, categories=ordem, ordered=True),
            "b": pd.Categorical(b, categories=ordem, ordered=True),
            "c": pd.Categorical(c, categories=ordem, ordered=True),
            "d": pd.Categorical(d, categories=["nao", "sim"]),
        }
    )


@pytest.fixture(scope="module")
def grafo_cadeia() -> Grafo:
    return Grafo.de_arestas([("a", "b"), ("b", "c")], nos=("a", "b", "c", "d"))


def test_ajustar_parametros_bayesiano_evita_zeros_e_valida_modelo(grafo_cadeia, dados_cadeia):
    modelo_bay = ajustar_parametros(grafo_cadeia, dados_cadeia, metodo="bayesiano")
    modelo_mle = ajustar_parametros(grafo_cadeia, dados_cadeia, metodo="mle")

    assert modelo_bay.check_model()
    assert modelo_mle.check_model()

    res_bay = resumo_cpts(modelo_bay)
    assert (res_bay["zeros"] == 0).all()
    assert set(res_bay["variavel"]) == {"a", "b", "c", "d"}


def test_ajustar_parametros_rejeita_metodo_invalido(grafo_cadeia, dados_cadeia):
    with pytest.raises(ValueError, match="método desconhecido"):
        ajustar_parametros(grafo_cadeia, dados_cadeia, metodo="desconhecido")


def test_tabela_cpt_preserva_ordem_dos_estados(grafo_cadeia, dados_cadeia):
    modelo = ajustar_parametros(grafo_cadeia, dados_cadeia, metodo="bayesiano")
    cpt_a = tabela_cpt(modelo, "a")
    cpt_c = tabela_cpt(modelo, "c")

    assert list(cpt_a.columns) == ["baixo", "medio", "alto"]
    assert np.isclose(cpt_a.iloc[0].sum(), 1.0)
    assert list(cpt_c.columns) == ["b", "baixo", "medio", "alto"]
    assert np.allclose(cpt_c[["baixo", "medio", "alto"]].sum(axis=1), 1.0)


def test_inferencia_respeita_d_separacao_e_propaga_evidencia(grafo_cadeia, dados_cadeia):
    modelo = ajustar_parametros(grafo_cadeia, dados_cadeia, metodo="bayesiano")

    p_c_dado_a_alto = consultar(modelo, "c", {"a": "alto"})
    p_c_dado_a_baixo = consultar(modelo, "c", {"a": "baixo"})
    assert p_c_dado_a_alto["alto"] > p_c_dado_a_baixo["alto"]

    p_c_dado_b = consultar(modelo, "c", {"b": "alto"})
    p_c_dado_b_e_a = consultar(modelo, "c", {"b": "alto", "a": "baixo"})
    assert np.allclose(p_c_dado_b.to_numpy(), p_c_dado_b_e_a.to_numpy())

    p_c_marginal = consultar(modelo, "c")
    p_c_dado_d = consultar(modelo, "c", {"d": "sim"})
    assert np.allclose(p_c_marginal.to_numpy(), p_c_dado_d.to_numpy())


def test_consultar_cenarios_retorna_tabela_normalizada(grafo_cadeia, dados_cadeia):
    modelo = ajustar_parametros(grafo_cadeia, dados_cadeia, metodo="bayesiano")
    tabela = consultar_cenarios(
        modelo,
        "c",
        {"marginal": {}, "a = alto": {"a": "alto"}, "a = baixo": {"a": "baixo"}},
    )
    assert list(tabela["cenario"]) == ["marginal", "a = alto", "a = baixo"]
    assert np.allclose(tabela[["baixo", "medio", "alto"]].sum(axis=1), 1.0)


def test_distribuicao_empirica_soma_um(dados_cadeia):
    emp = distribuicao_empirica(dados_cadeia, "c", "a")
    assert emp["n"].sum() == len(dados_cadeia)
    assert np.allclose(emp[["baixo", "medio", "alto"]].sum(axis=1), 1.0)


def test_sao_d_separados_cadeia_e_colisor():
    cadeia = Grafo.de_arestas([("a", "b"), ("b", "c")], nos=("a", "b", "c", "d"))
    assert not sao_d_separados(cadeia, "a", "c")
    assert sao_d_separados(cadeia, "a", "c", observado=["b"])
    assert sao_d_separados(cadeia, "a", "d")

    colisor = Grafo.de_arestas([("b", "a"), ("e", "a")])
    assert sao_d_separados(colisor, "b", "e")
    assert not sao_d_separados(colisor, "b", "e", observado=["a"])

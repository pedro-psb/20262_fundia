import numpy as np
import pandas as pd
import pytest

from tp3.estrutura import Grafo
from tp3.explicabilidade import (
    classificar_caminhos,
    contrafactuais,
    distancia_variacao_total,
    explicar_em_linguagem_natural,
    intervencao_do,
    sensibilidade_ablacao,
    verificar_suficiencia_cobertor,
)
from tp3.inferencia import ajustar_parametros, consultar


@pytest.fixture(scope="module")
def rede_sintetica():
    """Rede: r -> s -> g -> f, mais u desconexo."""
    rng = np.random.default_rng(7)
    n = 1500
    r = rng.choice(["a", "b"], size=n)
    s = np.where(rng.random(n) < 0.8, np.where(r == "a", "GP", "MS"), rng.choice(["GP", "MS"], n))
    g = np.where(
        rng.random(n) < 0.8,
        np.where(s == "GP", "alto", "baixo"),
        rng.choice(["baixo", "alto"], n),
    )
    f = np.where(
        rng.random(n) < 0.85,
        np.where(g == "baixo", 1, 0),
        rng.choice([0, 1], n),
    )
    u = rng.choice([1, 2, 3], size=n)
    df = pd.DataFrame(
        {
            "r": pd.Categorical(r, categories=["a", "b"]),
            "s": pd.Categorical(s, categories=["GP", "MS"]),
            "g": pd.Categorical(g, categories=["baixo", "alto"], ordered=True),
            "f": pd.Categorical(f, categories=[0, 1], ordered=True),
            "u": pd.Categorical(u, categories=[1, 2, 3], ordered=True),
        }
    )
    grafo = Grafo.de_arestas([("r", "s"), ("s", "g"), ("g", "f")], nos=("r", "s", "g", "f", "u"))
    modelo = ajustar_parametros(grafo, df, metodo="bayesiano", tamanho_amostra_equivalente=5)
    return grafo, modelo


def test_suficiencia_cobertor_zera_tvd(rede_sintetica):
    grafo, modelo = rede_sintetica
    ev = {"r": "b", "s": "GP", "f": 1, "u": 3}
    res = verificar_suficiencia_cobertor(grafo, modelo, "g", ev)

    assert res["cobertor"] == ["f", "s"]
    assert res["observadas_fora"] == ["r", "u"]
    assert np.isclose(res["tvd"], 0.0)


def test_classificar_caminhos_distingue_cobertor_bloqueado_e_desconexo(rede_sintetica):
    grafo, _ = rede_sintetica
    ev = {"r": "b", "s": "GP", "f": 1, "u": 3}
    tabela = classificar_caminhos(grafo, "g", ev).set_index("variavel")

    assert tabela.loc["s", "status"] == "direto (cobertor)"
    assert tabela.loc["f", "status"] == "direto (cobertor)"
    assert tabela.loc["r", "status"] == "bloqueado (d-separado)"
    assert tabela.loc["u", "status"] == "desconexo"


def test_sensibilidade_ablacao_zera_variaveis_fora_do_cobertor(rede_sintetica):
    _, modelo = rede_sintetica
    ev = {"r": "b", "s": "GP", "f": 1, "u": 3}
    sens = sensibilidade_ablacao(modelo, "g", "baixo", ev).set_index("variavel")

    assert sens.loc["f", "delta_ablacao"] > 0
    assert sens.loc["s", "delta_ablacao"] < 0
    assert np.isclose(sens.loc["r", "delta_ablacao"], 0.0)
    assert np.isclose(sens.loc["u", "delta_ablacao"], 0.0)
    assert abs(sens.loc["r", "delta_isolado"]) > 0.05


def test_intervencao_do_difere_de_observacao_em_filho_do_alvo(rede_sintetica):
    _, modelo = rede_sintetica
    ev = {"r": "b", "s": "GP", "f": 1, "u": 3}

    # Intervir no pai s altera g exatamente como condicionar em s (sem confundidores).
    p_do_s = intervencao_do(modelo, "g", {"s": "MS"}, ev)
    p_obs_s = consultar(modelo, "g", {**ev, "s": "MS"})
    assert np.allclose(p_do_s.to_numpy(), p_obs_s.to_numpy())

    # Intervir no filho f corta a aresta g -> f, tornando f irrelevante para g.
    p_do_f = intervencao_do(modelo, "g", {"f": 0}, ev)
    p_sem_f = consultar(modelo, "g", {k: v for k, v in ev.items() if k != "f"})
    assert np.allclose(p_do_f.to_numpy(), p_sem_f.to_numpy())


def test_contrafactuais_e_explicacao_natural(rede_sintetica):
    grafo, modelo = rede_sintetica
    ev = {"r": "b", "s": "GP", "f": 1, "u": 3}
    suf = verificar_suficiencia_cobertor(grafo, modelo, "g", ev)
    caminhos = classificar_caminhos(grafo, "g", ev)
    sens = sensibilidade_ablacao(modelo, "g", "baixo", ev)
    cf = contrafactuais(
        modelo,
        "g",
        "baixo",
        ev,
        [("f: 1 -> 0", "f", 0), ("s: GP -> MS", "s", "MS")],
    )

    assert len(cf) == 2
    assert cf.loc[0, "delta_obs"] < 0
    assert cf.loc[1, "delta_obs"] > 0

    texto = explicar_em_linguagem_natural(
        "o caso teste",
        "g",
        "baixo",
        consultar(modelo, "g"),
        consultar(modelo, "g", ev),
        suf,
        sens,
        caminhos,
        cf,
    )
    assert "cobertor de Markov" in texto
    assert "d-separação" in texto
    assert distancia_variacao_total(consultar(modelo, "g"), consultar(modelo, "g")) == 0.0

import pandas as pd
import pytest

from tp3 import dados


@pytest.fixture(scope="module")
def wdbc() -> pd.DataFrame:
    return dados.carregar_wdbc()


def test_wdbc_tem_formato_do_kaggle(wdbc):
    assert wdbc.shape == (569, 31)
    assert wdbc["diagnosis"].value_counts().to_dict() == {"B": 357, "M": 212}
    assert {"radius_mean", "concave points_se", "fractal dimension_worst"} <= set(wdbc.columns)


def test_wdbc_sem_valores_faltantes(wdbc):
    assert dados.valores_faltantes(wdbc).sum() == 0


def test_csv_do_kaggle_descarta_id_e_coluna_vazia(wdbc, tmp_path):
    kaggle = wdbc.copy()
    kaggle.insert(0, "id", range(len(kaggle)))
    kaggle["Unnamed: 32"] = float("nan")
    caminho = tmp_path / "data.csv"
    kaggle.to_csv(caminho, index=False)

    lido = dados.carregar_wdbc(caminho)

    assert list(lido.columns) == list(wdbc.columns)
    pd.testing.assert_frame_equal(lido, wdbc, check_dtype=False)


def test_selecao_remove_perimetro_e_area(wdbc):
    selecionado = dados.selecionar_variaveis(wdbc)
    assert "perimetro" not in selecionado and "area" not in selecionado
    assert len(selecionado.columns) == 9
    assert set(selecionado[dados.ALVO]) == set(dados.CLASSES)


def test_discretizacao_em_tercis_balanceados():
    df = pd.DataFrame({"x": range(90), dados.ALVO: ["benigno", "maligno"] * 45})
    discreto, limites = dados.discretizar_quantis(df)

    assert discreto["x"].value_counts().to_dict() == {"baixo": 30, "medio": 30, "alto": 30}
    assert discreto["x"].iloc[0] == "baixo" and discreto["x"].iloc[-1] == "alto"
    assert limites["x"][0] == 0 and limites["x"][-1] == 89 and len(limites["x"]) == 4
    assert dados.ALVO not in limites
    assert list(discreto[dados.ALVO]) == list(df[dados.ALVO])


def test_preprocessar_gera_variaveis_discretas():
    resultado = dados.preprocessar()
    assert resultado.discreto.shape == (569, 9)
    for coluna in resultado.limites:
        assert set(resultado.discreto[coluna].cat.categories) == set(dados.FAIXAS)
        contagens = resultado.discreto[coluna].value_counts()
        assert contagens.max() - contagens.min() <= 5  # empates nos limites

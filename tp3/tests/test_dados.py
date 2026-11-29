import pandas as pd
import pytest

from tp3 import dados


@pytest.fixture(scope="module")
def por() -> pd.DataFrame:
    return dados.carregar("por")


def test_carrega_as_duas_disciplinas(por):
    assert por.shape == (649, 33)
    assert dados.carregar("mat").shape == (395, 33)
    assert dados.valores_faltantes(por).sum() == 0


def test_le_csv_separado_por_virgula(por, tmp_path):
    caminho = tmp_path / "student-por.csv"
    por.to_csv(caminho, index=False)
    pd.testing.assert_frame_equal(dados.carregar(caminho=caminho), por)


def test_metadados_cobrem_todas_as_variaveis(por):
    agrupadas = [v for grupo in dados.GRUPOS.values() for v in grupo]
    assert sorted(agrupadas) == sorted(por.columns)
    assert set(dados.DESCRICOES) == set(por.columns)
    assert set(dados.NUMERICAS) | set(dados.ORDINAIS) <= set(por.columns)


def test_tipo(por):
    assert dados.tipo("G3", por) == "numérica"
    assert dados.tipo("Walc", por) == "ordinal"
    assert dados.tipo("sex", por) == "binária"
    assert dados.tipo("Mjob", por) == "nominal"


def test_cortes_sem_empates_coincidem_com_tercis():
    assert dados.cortes_quantis(pd.Series(range(90))) == [29.0, 59.0]


def test_cortes_nao_separam_valores_iguais():
    valores = pd.Series([0] * 50 + [1] * 10 + [2] * 20 + [3] * 20 + [4] * 30, name="x")
    cortes = dados.cortes_quantis(valores)
    assert cortes == [0.0, 2.0]  # faixas com 50, 30 e 50 valores


def test_cortes_exigem_valores_distintos_suficientes():
    with pytest.raises(ValueError):
        dados.cortes_quantis(pd.Series([1, 1, 2, 2], name="x"))


def test_discretizacao_usa_os_cortes():
    df = pd.DataFrame({"x": [0, 0, 1, 2, 3, 4, 5, 5, 6], "y": list("abcabcabc")})
    discreto, cortes = dados.discretizar_quantis(df, colunas=("x",))
    assert cortes == {"x": [1.0, 4.0]}
    assert list(discreto["x"]) == ["baixo"] * 3 + ["medio"] * 3 + ["alto"] * 3
    assert list(discreto["y"]) == list(df["y"])


def test_preprocessar_remove_notas_parciais():
    resultado = dados.preprocessar("por")
    assert resultado.original.shape == (649, 33)
    assert resultado.discreto.shape == (649, 31)
    assert not {"G1", "G2"} & set(resultado.discreto.columns)
    assert set(resultado.cortes) == {"age", "absences", "G3"}


def test_preprocessar_sem_remocao():
    assert dados.preprocessar("por", remover=()).discreto.shape == (649, 33)


def test_preprocessar_codifica_tudo_como_categoria():
    resultado = dados.preprocessar("por")
    discreto = resultado.discreto
    assert all(isinstance(t, pd.CategoricalDtype) for t in discreto.dtypes)
    for coluna in resultado.cortes:
        assert list(discreto[coluna].cat.categories) == list(dados.FAIXAS)
        contagens = discreto[coluna].value_counts()
        assert contagens.min() > len(discreto) / 6
    assert list(discreto["Walc"].cat.categories) == [1, 2, 3, 4, 5]
    assert discreto["Walc"].cat.ordered

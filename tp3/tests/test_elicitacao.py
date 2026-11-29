import matplotlib.pyplot as plt
import networkx as nx
import pytest

from tp3 import dados, elicitacao, grafico, relatorio
from tp3.estrutura import Grafo


def test_rede_elicitada_corresponde_a_estrutura_aprovada():
    rede = elicitacao.rede_elicitada()

    assert isinstance(rede, Grafo)
    assert len(rede.nos) == 10
    assert rede.nos == {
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
    }
    assert len(rede.dirigidas) == 14
    assert rede.dirigidas == {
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
    }
    assert not rede.nao_dirigidas


def test_rede_elicitada_e_um_dag_sem_lacos_ou_duplicidades():
    rede = elicitacao.rede_elicitada()
    dag = rede.para_dag()

    assert set(dag.nodes()) == rede.nos
    assert set(dag.edges()) == rede.dirigidas
    assert nx.is_directed_acyclic_graph(dag)
    assert nx.number_of_selfloops(dag) == 0
    assert len(elicitacao._ARESTAS) == len(rede.dirigidas)


def test_variaveis_elicitadas_constam_na_base_e_nos_metadados():
    base = dados.preprocessar("por")
    variaveis = elicitacao.rede_elicitada().nos

    assert base.discreto.shape[1] == 31
    assert variaveis <= set(base.original.columns)
    assert variaveis <= set(base.discreto.columns)
    assert variaveis <= dados.DESCRICOES.keys()
    assert variaveis <= {v for grupo in dados.GRUPOS.values() for v in grupo}


def test_rede_elicitada_rejeita_variavel_ausente_dos_metadados(monkeypatch):
    monkeypatch.delitem(dados.DESCRICOES, "Medu")

    with pytest.raises(ValueError, match="ausentes dos metadados.*Medu"):
        elicitacao.rede_elicitada()


@pytest.mark.parametrize(
    ("aresta", "mensagem"),
    [
        (("Medu", "higher"), "arestas duplicadas"),
        (("higher", "higher"), "laços"),
        (("G3", "studytime"), "ciclos dirigidos"),
        (("age", "G3"), "variáveis fora da elicitação"),
    ],
)
def test_rede_elicitada_rejeita_aresta_invalida(monkeypatch, aresta, mensagem):
    monkeypatch.setattr(elicitacao, "_ARESTAS", (*elicitacao._ARESTAS, aresta))

    with pytest.raises(ValueError, match=mensagem):
        elicitacao.rede_elicitada()


def test_salva_figura_da_rede_elicitada(tmp_path):
    rede = elicitacao.rede_elicitada()
    figura = grafico.figura_rede(rede, "Estrutura elicitada", grafico.posicoes(rede))
    destino = tmp_path / "rede-elicitada.png"

    try:
        assert relatorio.salvar_figura(figura, destino) == destino
        assert plt.imread(destino).size > 0
    finally:
        plt.close(figura)

"""Desenho de redes com posições fixas, para que figuras diferentes sejam comparáveis."""

from collections.abc import Iterable, Mapping

import matplotlib.pyplot as plt
import networkx as nx
from matplotlib.axes import Axes
from matplotlib.figure import Figure

from tp3.dados import ALVO
from tp3.estrutura import Comparacao, Grafo

COR_NO = "#dfe7f2"
COR_ALVO = "#f2d7d5"
CORES_COMPARACAO = {
    "mesma direção": "#2a7f3f",
    "direção oposta": "#d08a1c",
    "sem orientação": "#4a6fa5",
    "só neste": "#b03a2e",
}


def posicoes(nos: Iterable[str], centro: str = ALVO) -> dict[str, tuple[float, float]]:
    """``centro`` no meio e os demais nós em círculo, em ordem alfabética."""
    nos = sorted(set(nos))
    camadas = [[centro], [n for n in nos if n != centro]] if centro in nos else [nos]
    return {n: (float(x), float(y)) for n, (x, y) in nx.shell_layout(nos, camadas).items()}


def desenhar(
    grafo: Grafo,
    ax: Axes,
    titulo: str = "",
    pos: Mapping[str, tuple[float, float]] | None = None,
    cores: Mapping[frozenset[str], str] | None = None,
) -> None:
    """Desenha ``grafo`` em ``ax``; ``cores`` mapeia cada par do esqueleto a uma cor."""
    pos = dict(pos or posicoes(grafo.nos))
    cores = cores or {}
    g = nx.DiGraph()
    g.add_nodes_from(grafo.nos)
    cor_nos = [COR_ALVO if n == ALVO else COR_NO for n in g.nodes()]
    nx.draw_networkx_nodes(
        g, pos, ax=ax, node_color=cor_nos, node_size=2200, edgecolors="#555", linewidths=0.8
    )
    rotulos = {n: n.replace("_", "\n") for n in g.nodes()}
    nx.draw_networkx_labels(g, pos, labels=rotulos, ax=ax, font_size=8)
    for u, v in sorted(grafo.dirigidas):
        nx.draw_networkx_edges(
            g,
            pos,
            edgelist=[(u, v)],
            ax=ax,
            arrows=True,
            arrowsize=14,
            node_size=2200,
            width=1.6,
            edge_color=cores.get(frozenset((u, v)), "#333"),
        )
    for par in sorted(tuple(sorted(p)) for p in grafo.nao_dirigidas):
        nx.draw_networkx_edges(
            nx.Graph(g),
            pos,
            edgelist=[par],
            ax=ax,
            width=1.6,
            style="dashed",
            edge_color=cores.get(frozenset(par), "#333"),
        )
    ax.set_title(titulo)
    ax.set_axis_off()
    ax.margins(0.12)


def cores_da_comparacao(comparacao: Comparacao, lado: str) -> dict[frozenset[str], str]:
    """Cor de cada aresta do grafo ``lado`` (``"a"`` ou ``"b"``) segundo ``comparacao``."""
    cores: dict[frozenset[str], str] = {}
    for u, v in comparacao.mesma_direcao:
        cores[frozenset((u, v))] = CORES_COMPARACAO["mesma direção"]
    for u, v in comparacao.direcao_oposta:
        cores[frozenset((u, v))] = CORES_COMPARACAO["direção oposta"]
    for par in comparacao.sem_orientacao:
        cores[par] = CORES_COMPARACAO["sem orientação"]
    exclusivas = comparacao.so_a if lado == "a" else comparacao.so_b
    for par in exclusivas:
        cores[par] = CORES_COMPARACAO["só neste"]
    return cores


def figura_comparacao(
    a: Grafo, b: Grafo, titulo_a: str, titulo_b: str, comparacao: Comparacao
) -> Figure:
    """Dois grafos lado a lado com as arestas coloridas pela concordância entre eles."""
    pos = posicoes(a.nos | b.nos)
    fig, eixos = plt.subplots(1, 2, figsize=(11, 5.2))
    desenhar(a, eixos[0], titulo_a, pos, cores_da_comparacao(comparacao, "a"))
    desenhar(b, eixos[1], titulo_b, pos, cores_da_comparacao(comparacao, "b"))
    legenda = [
        plt.Line2D([0], [0], color=cor, lw=2, label=rotulo)
        for rotulo, cor in CORES_COMPARACAO.items()
    ]
    fig.legend(handles=legenda, loc="lower center", ncol=len(legenda), frameon=False)
    fig.tight_layout(rect=(0, 0.06, 1, 1))
    return fig

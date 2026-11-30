"""Desenho de redes com posições fixas, para que figuras diferentes sejam comparáveis."""

from collections.abc import Mapping, Sequence

import matplotlib.pyplot as plt
import networkx as nx
import numpy as np
import pandas as pd
from matplotlib.axes import Axes
from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

from tp3.dados import GRUPOS
from tp3.estrutura import Comparacao, Grafo

Posicoes = dict[str, tuple[float, float]]

CORES_GRUPOS = {
    "demográfico": "#e3e3e3",
    "familiar": "#f6dcc1",
    "escolar": "#d4e4f4",
    "social e saúde": "#f4d4d4",
    "notas": "#d5ecd4",
}
COR_GRUPO = {v: CORES_GRUPOS[g] for g, variaveis in GRUPOS.items() for v in variaveis}

CORES_COMPARACAO = {
    "mesma direção": "#2a7f3f",
    "direção oposta": "#d08a1c",
    "sem orientação": "#4a6fa5",
    "só neste": "#b03a2e",
}

TAMANHO_NO = 650


def posicoes(*grafos: Grafo) -> Posicoes:
    """Nós de ``grafos`` em círculo, agrupados na ordem de ``GRUPOS``.

    As posições não dependem das arestas, então redes diferentes sobre as mesmas
    variáveis ficam com o mesmo layout.
    """
    nos = set().union(*(g.nos for g in grafos))
    ordem = [v for variaveis in GRUPOS.values() for v in variaveis if v in nos]
    ordem += sorted(nos - set(ordem))
    angulos = np.pi / 2 - 2 * np.pi * np.arange(len(ordem)) / len(ordem)
    return {n: (float(np.cos(a)), float(np.sin(a))) for n, a in zip(ordem, angulos, strict=True)}


def desenhar(
    grafo: Grafo,
    ax: Axes,
    titulo: str = "",
    pos: Mapping[str, tuple[float, float]] | None = None,
    cores: Mapping[frozenset[str], str] | None = None,
) -> None:
    """Desenha ``grafo`` em ``ax``; ``cores`` mapeia cada par do esqueleto a uma cor.

    Nós coloridos pelo grupo da variável; arestas não dirigidas tracejadas.
    """
    pos = dict(pos or posicoes(grafo))
    cores = cores or {}
    g = nx.DiGraph()
    g.add_nodes_from(sorted(grafo.nos))
    nx.draw_networkx_nodes(
        g,
        pos,
        ax=ax,
        node_color=[COR_GRUPO.get(n, "#ffffff") for n in g.nodes()],
        node_size=TAMANHO_NO,
        edgecolors="#555",
        linewidths=0.8,
    )
    nx.draw_networkx_labels(g, pos, ax=ax, font_size=6.5)
    for u, v in sorted(grafo.dirigidas):
        nx.draw_networkx_edges(
            g,
            pos,
            edgelist=[(u, v)],
            ax=ax,
            arrows=True,
            arrowsize=12,
            node_size=TAMANHO_NO,
            width=1.4,
            edge_color=cores.get(frozenset((u, v)), "#333"),
        )
    for par in sorted(tuple(sorted(p)) for p in grafo.nao_dirigidas):
        nx.draw_networkx_edges(
            nx.Graph(g),
            pos,
            edgelist=[par],
            ax=ax,
            width=1.4,
            style="dashed",
            node_size=TAMANHO_NO,
            edge_color=cores.get(frozenset(par), "#333"),
        )
    ax.set_title(titulo)
    ax.set_axis_off()
    ax.margins(0.06)


def legenda_grupos() -> list[Patch]:
    return [Patch(facecolor=c, edgecolor="#555", label=g) for g, c in CORES_GRUPOS.items()]


def figura_rede(grafo: Grafo, titulo: str, pos: Mapping[str, tuple[float, float]]) -> Figure:
    fig, ax = plt.subplots(figsize=(9, 8))
    desenhar(grafo, ax, titulo, pos)
    fig.legend(handles=legenda_grupos(), loc="lower center", ncol=len(CORES_GRUPOS), frameon=False)
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    return fig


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
    a: Grafo,
    b: Grafo,
    titulo_a: str,
    titulo_b: str,
    comparacao: Comparacao,
    pos: Mapping[str, tuple[float, float]] | None = None,
) -> Figure:
    """Dois grafos lado a lado com as arestas coloridas pela concordância entre eles."""
    pos = dict(pos or posicoes(a, b))
    fig, eixos = plt.subplots(1, 2, figsize=(18, 9))
    desenhar(a, eixos[0], titulo_a, pos, cores_da_comparacao(comparacao, "a"))
    desenhar(b, eixos[1], titulo_b, pos, cores_da_comparacao(comparacao, "b"))
    legenda = [
        Line2D([0], [0], color=cor, lw=2, label=rotulo) for rotulo, cor in CORES_COMPARACAO.items()
    ]
    fig.legend(handles=legenda, loc="lower center", ncol=len(legenda), frameon=False)
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    return fig


def figura_barras_probabilidades(
    tabela: pd.DataFrame,
    coluna_rotulo: str,
    colunas_estados: Sequence[str],
    titulo: str,
    cores: Sequence[str] = ("#c45b52", "#d9a74a", "#4e8a64"),
) -> Figure:
    """Barras empilhadas horizontais de distribuições de probabilidade por cenário."""
    n = len(tabela)
    fig, ax = plt.subplots(figsize=(9, max(3.2, 0.45 * n + 1.4)))
    y = np.arange(n)
    esquerda = np.zeros(n)
    for estado, cor in zip(colunas_estados, cores, strict=True):
        valores = tabela[estado].to_numpy(dtype=float)
        ax.barh(y, valores, left=esquerda, color=cor, height=0.65, label=estado)
        for i, v in enumerate(valores):
            if v >= 0.08:
                ax.text(
                    esquerda[i] + v / 2,
                    y[i],
                    f"{100 * v:.0f}%",
                    ha="center",
                    va="center",
                    color="white",
                    fontsize=8,
                    fontweight="bold",
                )
        esquerda = esquerda + valores
    ax.set_yticks(y)
    ax.set_yticklabels(tabela[coluna_rotulo])
    ax.invert_yaxis()
    ax.set_xlim(0, 1)
    ax.set_xlabel("Probabilidade")
    ax.set_title(titulo)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(
        loc="lower center",
        bbox_to_anchor=(0.5, -0.22),
        ncol=len(colunas_estados),
        frameon=False,
    )
    fig.tight_layout()
    return fig


def figura_sensibilidade(
    tabela: pd.DataFrame,
    titulo: str,
    coluna_delta: str = "delta_ablacao",
) -> Figure:
    """Gráfico divergente do impacto (em pontos percentuais) de cada evidência na predição."""
    n = len(tabela)
    fig, ax = plt.subplots(figsize=(8.5, max(3.0, 0.42 * n + 1.2)))
    rotulos = [f"{r['variavel']} = {r['valor']}" for _, r in tabela.iterrows()]
    valores = 100.0 * tabela[coluna_delta].to_numpy(dtype=float)
    cores = ["#c45b52" if v > 0 else "#4e8a64" if v < 0 else "#999999" for v in valores]
    y = np.arange(n)

    ax.barh(y, valores, color=cores, height=0.62)
    ax.axvline(0.0, color="#333333", lw=1.0)
    limite = max(float(np.max(np.abs(valores))) * 1.22, 10.0)
    ax.set_xlim(-limite, limite)
    for i, v in enumerate(valores):
        desloc = limite * 0.02
        alinhamento = "left" if v >= 0 else "right"
        x = v + desloc if v >= 0 else v - desloc
        ax.text(x, y[i], f"{v:+.1f} p.p.", va="center", ha=alinhamento, fontsize=8.5)

    ax.set_yticks(y)
    ax.set_yticklabels(rotulos)
    ax.invert_yaxis()
    ax.set_xlabel("Variação em P(G3 = baixo) pela presença da evidência (p.p.)")
    ax.set_title(titulo)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    fig.tight_layout()
    return fig

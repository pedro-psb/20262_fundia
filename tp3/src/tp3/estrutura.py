"""Aprendizado de estrutura e comparação entre grafos.

Um grafo é tratado como um par (arestas dirigidas, arestas não dirigidas), o que
cobre tanto DAGs (Hill-Climbing) quanto PDAGs (PC, que só orienta o que os
testes de independência permitem).
"""

import warnings
from collections import Counter
from collections.abc import Callable, Iterable
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass

import networkx as nx
import numpy as np
import pandas as pd

with warnings.catch_warnings():
    warnings.simplefilter("ignore", FutureWarning)
    from pgmpy.base import DAG, PDAG
    from pgmpy.causal_discovery import PC, HillClimbSearch
    from pgmpy.structure_score import BIC

Aresta = tuple[str, str]


@dataclass(frozen=True)
class Grafo:
    """Arestas dirigidas ``(pai, filho)`` e não dirigidas ``frozenset({a, b})``."""

    nos: frozenset[str]
    dirigidas: frozenset[Aresta]
    nao_dirigidas: frozenset[frozenset[str]] = frozenset()

    @classmethod
    def de_arestas(
        cls,
        dirigidas: Iterable[Aresta],
        nao_dirigidas: Iterable[Iterable[str]] = (),
        nos: Iterable[str] = (),
    ) -> "Grafo":
        dirigidas_ = frozenset(dirigidas)
        nao_dirigidas_ = frozenset(frozenset(a) for a in nao_dirigidas)
        todos = (
            set(nos) | {v for a in dirigidas_ for v in a} | {v for a in nao_dirigidas_ for v in a}
        )
        return cls(frozenset(todos), dirigidas_, nao_dirigidas_)

    @classmethod
    def de_pgmpy(cls, grafo: DAG | PDAG) -> "Grafo":
        if isinstance(grafo, PDAG):
            return cls.de_arestas(grafo.directed_edges, grafo.undirected_edges, grafo.nodes())
        return cls.de_arestas(grafo.edges(), (), grafo.nodes())

    @property
    def esqueleto(self) -> frozenset[frozenset[str]]:
        return frozenset(frozenset(a) for a in self.dirigidas) | self.nao_dirigidas

    def pais(self, no: str) -> set[str]:
        return {p for p, f in self.dirigidas if f == no}

    def vizinhos(self, no: str) -> set[str]:
        return {v for a in self.esqueleto if no in a for v in a if v != no}

    def subgrafo(self, nos: Iterable[str]) -> "Grafo":
        """Subgrafo induzido por ``nos`` (mantém apenas arestas entre nós do conjunto)."""
        selecionados = frozenset(nos) & self.nos
        dirigidas = frozenset(
            (u, v) for u, v in self.dirigidas if u in selecionados and v in selecionados
        )
        nao_dirigidas = frozenset(par for par in self.nao_dirigidas if par <= selecionados)
        return Grafo(selecionados, dirigidas, nao_dirigidas)

    def para_dag(self) -> DAG:
        """DAG com as arestas dirigidas; as não dirigidas são orientadas pela ordem alfabética
        quando isso não cria ciclo (e no sentido oposto, caso contrário)."""
        dag = nx.DiGraph()
        dag.add_nodes_from(self.nos)
        dag.add_edges_from(self.dirigidas)
        for a, b in sorted(tuple(sorted(par)) for par in self.nao_dirigidas):
            dag.add_edge(a, b)
            if not nx.is_directed_acyclic_graph(dag):
                dag.remove_edge(a, b)
                dag.add_edge(b, a)
        resultado = DAG()
        resultado.add_nodes_from(dag.nodes())
        resultado.add_edges_from(dag.edges())
        return resultado


def aprender_hill_climbing(
    dados: pd.DataFrame,
    score: str = "bic-d",
    max_indegree: int | None = None,
) -> Grafo:
    """Hill-Climbing (com lista tabu) a partir do grafo vazio, maximizando ``score``."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        busca = HillClimbSearch(
            scoring_method=score,
            max_indegree=max_indegree,
            return_type="dag",
            show_progress=False,
        ).fit(dados)
    return Grafo.de_pgmpy(busca.causal_graph_)


def aprender_pc(
    dados: pd.DataFrame,
    significancia: float = 0.01,
    teste: str = "chi_square",
    max_condicionantes: int = 5,
) -> Grafo:
    """PC estável com teste de independência condicional ``teste``; retorna um PDAG."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        busca = PC(
            variant="stable",
            ci_test=teste,
            significance_level=significancia,
            max_cond_vars=max_condicionantes,
            return_type="pdag",
            n_jobs=1,
            show_progress=False,
        ).fit(dados)
    return Grafo.de_pgmpy(busca.causal_graph_)


def score_bic(dados: pd.DataFrame, grafo: Grafo) -> float:
    """BIC do grafo nos dados (arestas não dirigidas são orientadas com ``para_dag``)."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return float(BIC(dados).score(grafo.para_dag()))


@dataclass(frozen=True)
class Comparacao:
    """Arestas de ``a`` e ``b`` classificadas pela concordância de esqueleto e orientação."""

    mesma_direcao: frozenset[Aresta]
    direcao_oposta: frozenset[Aresta]  # orientação de ``a``
    sem_orientacao: frozenset[frozenset[str]]  # não dirigida em ``a`` ou em ``b``
    so_a: frozenset[frozenset[str]]
    so_b: frozenset[frozenset[str]]

    @property
    def em_comum(self) -> int:
        return len(self.mesma_direcao) + len(self.direcao_oposta) + len(self.sem_orientacao)

    @property
    def shd(self) -> int:
        """Structural Hamming distance: arestas faltando, sobrando ou com orientação diferente."""
        return len(self.so_a) + len(self.so_b) + len(self.direcao_oposta) + len(self.sem_orientacao)

    def resumo(self) -> dict[str, int]:
        return {
            "mesma direção": len(self.mesma_direcao),
            "direção oposta": len(self.direcao_oposta),
            "sem orientação": len(self.sem_orientacao),
            "só no primeiro": len(self.so_a),
            "só no segundo": len(self.so_b),
            "SHD": self.shd,
        }


def comparar(a: Grafo, b: Grafo) -> Comparacao:
    """Compara ``a`` com ``b``. Aresta não dirigida em só um dos lados conta como
    ``sem_orientacao`` (e soma 1 no SHD); não dirigida nos dois conta como concordância."""
    mesma: set[Aresta] = set()
    oposta: set[Aresta] = set()
    sem: set[frozenset[str]] = set()
    for par in a.esqueleto & b.esqueleto:
        u, v = sorted(par)
        orient_a = (u, v) if (u, v) in a.dirigidas else (v, u) if (v, u) in a.dirigidas else None
        orient_b = (u, v) if (u, v) in b.dirigidas else (v, u) if (v, u) in b.dirigidas else None
        if orient_a is None and orient_b is None:
            mesma.add((u, v))
        elif orient_a is None or orient_b is None:
            sem.add(par)
        elif orient_a == orient_b:
            mesma.add(orient_a)
        else:
            oposta.add(orient_a)
    return Comparacao(
        mesma_direcao=frozenset(mesma),
        direcao_oposta=frozenset(oposta),
        sem_orientacao=frozenset(sem),
        so_a=a.esqueleto - b.esqueleto,
        so_b=b.esqueleto - a.esqueleto,
    )


def cobertor_de_markov(grafo: Grafo, no: str) -> set[str]:
    """Pais, filhos e outros pais dos filhos de ``no`` (vizinhos não dirigidos incluídos)."""
    filhos = {f for p, f in grafo.dirigidas if p == no}
    coparentes = {p for f in filhos for p in grafo.pais(f)}
    return (grafo.vizinhos(no) | coparentes) - {no}


def _aprender_reamostra(
    aprender: Callable[[pd.DataFrame], Grafo], dados: pd.DataFrame, indices: np.ndarray
) -> Grafo:
    return aprender(dados.iloc[indices].reset_index(drop=True))


def estabilidade_bootstrap(
    dados: pd.DataFrame,
    aprender: Callable[[pd.DataFrame], Grafo],
    n_amostras: int = 100,
    semente: int = 0,
    processos: int | None = None,
) -> pd.DataFrame:
    """Frequência de cada aresta do esqueleto (e de cada orientação) em reamostragens.

    As reamostragens são sorteadas a partir de ``semente`` e aprendidas em paralelo
    por até ``processos`` processos (padrão: um por CPU); ``aprender`` precisa ser
    uma função de módulo. Colunas: ``u``, ``v`` (ordem alfabética), ``frequencia``
    (esqueleto), ``u->v``, ``v->u`` e ``u-v`` (fração das reamostragens com cada
    orientação).
    """
    rng = np.random.default_rng(semente)
    reamostras = [rng.integers(0, len(dados), size=len(dados)) for _ in range(n_amostras)]
    with ProcessPoolExecutor(max_workers=processos) as executor:
        grafos = list(
            executor.map(
                _aprender_reamostra,
                [aprender] * n_amostras,
                [dados] * n_amostras,
                reamostras,
            )
        )
    esqueleto: Counter[frozenset[str]] = Counter()
    orientacao: Counter[tuple[str, str] | frozenset[str]] = Counter()
    for grafo in grafos:
        esqueleto.update(grafo.esqueleto)
        orientacao.update(grafo.dirigidas)
        orientacao.update(grafo.nao_dirigidas)
    linhas = []
    for par, contagem in esqueleto.items():
        u, v = sorted(par)
        linhas.append(
            {
                "u": u,
                "v": v,
                "frequencia": contagem / n_amostras,
                "u->v": orientacao[(u, v)] / n_amostras,
                "v->u": orientacao[(v, u)] / n_amostras,
                "u-v": orientacao[par] / n_amostras,
            }
        )
    colunas = ["u", "v", "frequencia", "u->v", "v->u", "u-v"]
    tabela = pd.DataFrame(linhas, columns=colunas)
    return tabela.sort_values(["frequencia", "u", "v"], ascending=[False, True, True]).reset_index(
        drop=True
    )

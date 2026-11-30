"""Explicabilidade de predições em redes bayesianas.

Cobre suficiência do cobertor de Markov, classificação de caminhos de influência
(d-separação), análise de sensibilidade por ablação, contrafactuais observacionais
versus intervenções causais (operador ``do``) e geração de explicação em linguagem
natural.
"""

import warnings
from collections.abc import Mapping, Sequence
from typing import Any

import networkx as nx
import numpy as np
import pandas as pd

from tp3.estrutura import Grafo, cobertor_de_markov
from tp3.inferencia import consultar, sao_d_separados

with warnings.catch_warnings():
    warnings.simplefilter("ignore", FutureWarning)
    from pgmpy.factors.discrete import TabularCPD
    from pgmpy.models import DiscreteBayesianNetwork


def distancia_variacao_total(p: pd.Series, q: pd.Series) -> float:
    """Distância de variação total (TVD) entre duas distribuições sobre os mesmos estados."""
    q_alinhada = q.reindex(p.index)
    return float(0.5 * np.sum(np.abs(p.to_numpy(dtype=float) - q_alinhada.to_numpy(dtype=float))))


def verificar_suficiencia_cobertor(
    grafo: Grafo,
    modelo: DiscreteBayesianNetwork,
    alvo: str,
    evidencia: Mapping[str, Any],
) -> dict[str, Any]:
    """Compara ``P(alvo | evidencia)`` com ``P(alvo | evidencia restrita ao cobertor)``."""
    cobertor = cobertor_de_markov(grafo, alvo)
    ev_cobertor = {k: v for k, v in evidencia.items() if k in cobertor}
    ev_fora = {k: v for k, v in evidencia.items() if k not in cobertor}

    dist_completa = consultar(modelo, alvo, evidencia)
    dist_cobertor = consultar(modelo, alvo, ev_cobertor)
    return {
        "cobertor": sorted(cobertor),
        "observadas_no_cobertor": sorted(ev_cobertor),
        "observadas_fora": sorted(ev_fora),
        "dist_completa": dist_completa,
        "dist_cobertor": dist_cobertor,
        "tvd": distancia_variacao_total(dist_completa, dist_cobertor),
    }


def classificar_caminhos(
    grafo: Grafo,
    alvo: str,
    evidencia: Mapping[str, Any],
    variaveis: Sequence[str] | None = None,
) -> pd.DataFrame:
    """Classifica cada variável observada quanto ao cobertor, conectividade e d-separação."""
    cobertor = cobertor_de_markov(grafo, alvo)
    nao_dirigido = nx.Graph()
    nao_dirigido.add_nodes_from(grafo.nos)
    nao_dirigido.add_edges_from(grafo.dirigidas)
    nao_dirigido.add_edges_from(tuple(par) for par in grafo.nao_dirigidas)

    lista = list(variaveis) if variaveis is not None else sorted(evidencia)
    linhas = []
    for var in lista:
        no_cobertor = var in cobertor
        tem_caminho = nx.has_path(nao_dirigido, var, alvo)
        caminho = (
            " -- ".join(nx.shortest_path(nao_dirigido, var, alvo)) if tem_caminho else "--"
        )
        restante = set(evidencia) - {var}
        ativo = not sao_d_separados(grafo, alvo, var, observado=restante)
        if no_cobertor:
            status = "direto (cobertor)"
        elif not tem_caminho:
            status = "desconexo"
        elif ativo:
            status = "ativo indireto"
        else:
            status = "bloqueado (d-separado)"
        linhas.append(
            {
                "variavel": var,
                "valor": evidencia[var],
                "status": status,
                "caminho_mais_curto": caminho,
            }
        )
    return pd.DataFrame(linhas)


def sensibilidade_ablacao(
    modelo: DiscreteBayesianNetwork,
    alvo: str,
    estado_foco: Any,
    evidencia: Mapping[str, Any],
    variaveis: Sequence[str] | None = None,
) -> pd.DataFrame:
    """Mede o impacto isolado e por ablação (leave-one-out) de cada variável em ``evidencia``."""
    marginal = consultar(modelo, alvo)
    base = consultar(modelo, alvo, evidencia)
    p_marg = float(marginal[estado_foco])
    p_base = float(base[estado_foco])

    lista = list(variaveis) if variaveis is not None else sorted(evidencia)
    linhas = []
    for var in lista:
        isolada = consultar(modelo, alvo, {var: evidencia[var]})
        ev_sem = {k: v for k, v in evidencia.items() if k != var}
        sem = consultar(modelo, alvo, ev_sem)
        p_iso = float(isolada[estado_foco])
        p_sem = float(sem[estado_foco])
        linhas.append(
            {
                "variavel": var,
                "valor": evidencia[var],
                "prob_isolada": p_iso,
                "delta_isolado": p_iso - p_marg,
                "prob_sem": p_sem,
                "delta_ablacao": p_base - p_sem,
                "tvd_ablacao": distancia_variacao_total(base, sem),
            }
        )
    tabela = pd.DataFrame(linhas)
    return tabela.sort_values(
        by=["delta_ablacao", "delta_isolado"],
        key=lambda s: s.abs(),
        ascending=False,
    ).reset_index(drop=True)


def intervencao_do(
    modelo: DiscreteBayesianNetwork,
    alvo: str,
    intervencao: Mapping[str, Any],
    evidencia_restante: Mapping[str, Any] | None = None,
) -> pd.Series:
    """Calcula ``P(alvo | do(intervencao), evidencia_restante)`` via mutilação do grafo.

    Remove todas as arestas entrantes nos nós sob intervenção e fixa suas CPTs em
    probabilidade 1 para o valor intervindo.
    """
    mutilada = DiscreteBayesianNetwork()
    mutilada.add_nodes_from(modelo.nodes())
    arestas_mantidas = [(u, v) for u, v in modelo.edges() if v not in intervencao]
    mutilada.add_edges_from(arestas_mantidas)

    novas_cpds = []
    for no in modelo.nodes():
        cpd_orig = modelo.get_cpds(no)
        if no in intervencao:
            estados = list(cpd_orig.state_names[no])
            valor_alvo = intervencao[no]
            if valor_alvo not in estados:
                raise ValueError(f"{no}: valor {valor_alvo!r} ausente dos estados {estados}")
            vetor = [[1.0 if s == valor_alvo else 0.0] for s in estados]
            novas_cpds.append(
                TabularCPD(
                    variable=no,
                    variable_card=len(estados),
                    values=vetor,
                    state_names={no: estados},
                )
            )
        else:
            novas_cpds.append(cpd_orig.copy())
    mutilada.add_cpds(*novas_cpds)
    mutilada.check_model()

    ev = {k: v for k, v in (evidencia_restante or {}).items() if k not in intervencao}
    return consultar(mutilada, alvo, ev)


def contrafactuais(
    modelo: DiscreteBayesianNetwork,
    alvo: str,
    estado_foco: Any,
    evidencia: Mapping[str, Any],
    alteracoes: Sequence[tuple[str, str, Any]],
) -> pd.DataFrame:
    """Compara contrafactuais observacionais e intervenções ``do`` para ``alteracoes``.

    Cada item de ``alteracoes`` é ``(descricao, variavel, novo_valor)``.
    """
    base = consultar(modelo, alvo, evidencia)
    p_base = float(base[estado_foco])

    linhas = []
    for descricao, var, novo_valor in alteracoes:
        ev_alt = dict(evidencia)
        ev_alt[var] = novo_valor
        dist_obs = consultar(modelo, alvo, ev_alt)
        dist_do = intervencao_do(modelo, alvo, {var: novo_valor}, evidencia)
        p_obs = float(dist_obs[estado_foco])
        p_do = float(dist_do[estado_foco])
        classe_obs = str(dist_obs.idxmax())
        linhas.append(
            {
                "alteracao": descricao,
                "prob_obs": p_obs,
                "delta_obs": p_obs - p_base,
                "classe_obs": classe_obs,
                "prob_do": p_do,
                "delta_do": p_do - p_base,
            }
        )
    return pd.DataFrame(linhas)


def explicar_em_linguagem_natural(
    identificador: str,
    alvo: str,
    estado_foco: Any,
    marginal: pd.Series,
    posterior: pd.Series,
    suficiencia: Mapping[str, Any],
    sensibilidade: pd.DataFrame,
    caminhos: pd.DataFrame,
    tabela_contrafactuais: pd.DataFrame,
) -> str:
    """Gera uma explicação determinística em português a partir das análises da rede."""
    p_marg = 100.0 * float(marginal[estado_foco])
    p_post = 100.0 * float(posterior[estado_foco])
    classe_predita = str(posterior.idxmax())

    ativos = sensibilidade[sensibilidade["delta_ablacao"].abs() > 1e-6]
    pro = ativos[ativos["delta_ablacao"] > 0]
    contra = ativos[ativos["delta_ablacao"] < 0]

    def _fmt_lista(df: pd.DataFrame) -> str:
        return ", ".join(
            f"`{r['variavel']} = {r['valor']}` ({100.0 * r['delta_ablacao']:+.1f} p.p.)"
            for _, r in df.iterrows()
        )

    bloqueadas = caminhos[caminhos["status"] == "bloqueado (d-separado)"]["variavel"].tolist()
    desconexas = caminhos[caminhos["status"] == "desconexo"]["variavel"].tolist()

    melhor_cf = tabela_contrafactuais.loc[tabela_contrafactuais["delta_obs"].idxmin()]

    partes = [
        f"Para {identificador}, a rede prevê `{alvo} = {classe_predita}`, elevando "
        f"$P({alvo} = \\text{{{estado_foco}}})$ de {p_marg:.1f}% (marginal) para {p_post:.1f}%.",
        f"Pela propriedade do cobertor de Markov, apenas as {len(suficiencia['cobertor'])} "
        f"variáveis vizinhas ({', '.join(f'`{v}`' for v in suficiencia['cobertor'])}) determinam "
        f"essa predição (TVD entre evidência completa e restrita ao cobertor = "
        f"{suficiencia['tvd']:.4f}).",
    ]
    if not pro.empty:
        partes.append(f"O principal fator que aumenta o risco é {_fmt_lista(pro)}.")
    if not contra.empty:
        partes.append(f"Em sentido oposto, atuam como fatores protetores {_fmt_lista(contra)}.")
    if bloqueadas or desconexas:
        blq = ", ".join(f"`{v}`" for v in bloqueadas) or "nenhuma"
        dsc = ", ".join(f"`{v}`" for v in desconexas) or "nenhuma"
        partes.append(
            f"As demais variáveis analisadas não alteram a predição por duas razões estruturais: "
            f"{blq} ficam bloqueadas por d-separação ao observar o cobertor, enquanto {dsc} "
            f"estão em componentes desconexas de `{alvo}` na rede aprendida."
        )
    partes.append(
        f"No cenário contrafactual observacional mais impactante ({melhor_cf['alteracao']}), "
        f"$P({alvo} = \\text{{{estado_foco}}})$ cai para {100.0 * melhor_cf['prob_obs']:.1f}% "
        f"({100.0 * melhor_cf['delta_obs']:+.1f} p.p., mudando a classe prevista para "
        f"`{melhor_cf['classe_obs']}`)."
    )
    return " ".join(partes)

"""Carga e pré-processamento do Student Alcohol Consumption.

O conjunto do Kaggle (``uciml/student-alcohol-consumption``) é o *Student
Performance* do UCI (Cortez e Silva, 2008): alunos de duas escolas secundárias
portuguesas, com dados demográficos, familiares, escolares, de hábitos (inclusive
consumo de álcool) e as notas dos três períodos. Há um arquivo por disciplina:
``student-por.csv`` (português, 649 alunos) e ``student-mat.csv`` (matemática,
395 alunos). As cópias do UCI usam ``;`` como separador e as do Kaggle, ``,``.
"""

from dataclasses import dataclass
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd

DIRETORIO_DADOS = Path(__file__).resolve().parents[2] / "data"
DISCIPLINAS = {"por": "student-por.csv", "mat": "student-mat.csv"}
FAIXAS = ("baixo", "medio", "alto")

# Numéricas com muitos valores distintos: discretizadas em faixas por quantis.
NUMERICAS = ("age", "absences", "G1", "G2", "G3")

# Notas parciais: quase determinam G3 e escondem o efeito das demais variáveis sobre ela.
REMOVIDAS = ("G1", "G2")

# Escalas inteiras curtas: já são categorias ordenadas e ficam com os níveis originais.
ORDINAIS = (
    "Medu",
    "Fedu",
    "traveltime",
    "studytime",
    "failures",
    "famrel",
    "freetime",
    "goout",
    "Dalc",
    "Walc",
    "health",
)

GRUPOS: dict[str, tuple[str, ...]] = {
    "demográfico": ("school", "sex", "age", "address"),
    "familiar": (
        "famsize",
        "Pstatus",
        "Medu",
        "Fedu",
        "Mjob",
        "Fjob",
        "guardian",
        "famrel",
        "famsup",
    ),
    "escolar": (
        "reason",
        "traveltime",
        "studytime",
        "failures",
        "schoolsup",
        "paid",
        "activities",
        "nursery",
        "higher",
        "absences",
    ),
    "social e saúde": ("internet", "romantic", "freetime", "goout", "Dalc", "Walc", "health"),
    "notas": ("G1", "G2", "G3"),
}

DESCRICOES: dict[str, str] = {
    "school": "escola (GP: Gabriel Pereira, MS: Mousinho da Silveira)",
    "sex": "sexo (F, M)",
    "age": "idade (15 a 22 anos)",
    "address": "endereço urbano (U) ou rural (R)",
    "famsize": "tamanho da família (LE3: até 3, GT3: mais de 3)",
    "Pstatus": "pais moram juntos (T) ou separados (A)",
    "Medu": "escolaridade da mãe (0: nenhuma a 4: superior)",
    "Fedu": "escolaridade do pai (0: nenhuma a 4: superior)",
    "Mjob": "profissão da mãe",
    "Fjob": "profissão do pai",
    "reason": "motivo da escolha da escola",
    "guardian": "responsável pelo aluno",
    "traveltime": "tempo de deslocamento até a escola (1: <15 min a 4: >1 h)",
    "studytime": "tempo de estudo semanal (1: <2 h a 4: >10 h)",
    "failures": "reprovações anteriores (0 a 3)",
    "schoolsup": "apoio educacional extra da escola",
    "famsup": "apoio educacional da família",
    "paid": "aulas particulares pagas na disciplina",
    "activities": "atividades extracurriculares",
    "nursery": "frequentou a pré-escola",
    "higher": "quer fazer ensino superior",
    "internet": "acesso à internet em casa",
    "romantic": "em um relacionamento amoroso",
    "famrel": "qualidade das relações familiares (1 a 5)",
    "freetime": "tempo livre depois da escola (1 a 5)",
    "goout": "frequência com que sai com amigos (1 a 5)",
    "Dalc": "consumo de álcool em dias úteis (1 a 5)",
    "Walc": "consumo de álcool no fim de semana (1 a 5)",
    "health": "estado de saúde (1 a 5)",
    "absences": "número de faltas",
    "G1": "nota do 1º período (0 a 20)",
    "G2": "nota do 2º período (0 a 20)",
    "G3": "nota final (0 a 20)",
}


def tipo(variavel: str, dados: pd.DataFrame) -> str:
    """``numérica``, ``ordinal``, ``binária`` ou ``nominal``."""
    if variavel in NUMERICAS:
        return "numérica"
    if variavel in ORDINAIS:
        return "ordinal"
    return "binária" if dados[variavel].nunique() == 2 else "nominal"


def carregar(disciplina: str = "por", caminho: Path | str | None = None) -> pd.DataFrame:
    """Lê o CSV de uma disciplina (``por`` ou ``mat``); detecta ``;`` ou ``,`` como separador."""
    caminho = Path(caminho) if caminho is not None else DIRETORIO_DADOS / DISCIPLINAS[disciplina]
    return pd.read_csv(caminho, sep=None, engine="python")


def valores_faltantes(df: pd.DataFrame) -> pd.Series:
    """Quantidade de valores faltantes por coluna."""
    return df.isna().sum()


def cortes_quantis(valores: pd.Series, n_faixas: int = 3) -> list[float]:
    """Cortes que dividem ``valores`` em ``n_faixas`` faixas de frequência mais próxima possível.

    Com valores distintos, coincide com os quantis. Com empates (ex.: muitos zeros),
    os cortes ficam entre valores distintos, de modo que valores iguais nunca caem
    em faixas diferentes; entre as divisões possíveis, escolhe a que minimiza a soma
    dos quadrados dos desvios em relação a ``len(valores) / n_faixas``. Retorna os
    ``n_faixas - 1`` cortes; a faixa ``i`` é ``(corte[i-1], corte[i]]``.
    """
    contagens = valores.value_counts().sort_index()
    if len(contagens) < n_faixas:
        raise ValueError(
            f"{valores.name}: {len(contagens)} valores distintos para {n_faixas} faixas"
        )
    acumulado = np.concatenate([[0], np.cumsum(contagens.to_numpy())])
    alvo = len(valores) / n_faixas
    melhor: tuple[float, tuple[int, ...]] | None = None
    for fronteiras in combinations(range(1, len(contagens)), n_faixas - 1):
        limites = (0, *fronteiras, len(contagens))
        tamanhos = np.diff(acumulado[list(limites)])
        custo = float(np.sum((tamanhos - alvo) ** 2))
        if melhor is None or custo < melhor[0]:
            melhor = (custo, fronteiras)
    assert melhor is not None
    return [float(contagens.index[i - 1]) for i in melhor[1]]


def discretizar_quantis(
    df: pd.DataFrame,
    colunas: tuple[str, ...] = NUMERICAS,
    rotulos: tuple[str, ...] = FAIXAS,
) -> tuple[pd.DataFrame, dict[str, list[float]]]:
    """Substitui ``colunas`` por faixas ordenadas (``rotulos``) definidas por ``cortes_quantis``.

    Colunas ausentes em ``df`` são ignoradas. Retorna o novo DataFrame e os cortes
    de cada coluna discretizada.
    """
    discreto = df.copy()
    cortes: dict[str, list[float]] = {}
    for coluna in (c for c in colunas if c in df.columns):
        cortes[coluna] = cortes_quantis(df[coluna], len(rotulos))
        bordas = [-np.inf, *cortes[coluna], np.inf]
        discreto[coluna] = pd.cut(df[coluna], bins=bordas, labels=list(rotulos), right=True)
    return discreto, cortes


def selecionar(df: pd.DataFrame, remover: tuple[str, ...] = REMOVIDAS) -> pd.DataFrame:
    """Remove as variáveis ``remover``."""
    return df.drop(columns=list(remover))


def codificar(df: pd.DataFrame) -> pd.DataFrame:
    """Converte todas as colunas em ``Categorical`` (ordenado nas ordinais e nas faixas)."""
    codificado = pd.DataFrame(index=df.index)
    for coluna in df.columns:
        serie = df[coluna]
        if isinstance(serie.dtype, pd.CategoricalDtype):
            codificado[coluna] = serie.cat.as_ordered()
        elif coluna in ORDINAIS:
            niveis = sorted(serie.unique())
            codificado[coluna] = pd.Categorical(serie, categories=niveis, ordered=True)
        else:
            codificado[coluna] = pd.Categorical(serie)
    return codificado


@dataclass
class Preprocessamento:
    """Etapas intermediárias do pré-processamento, para inspeção e relatório."""

    original: pd.DataFrame
    selecionado: pd.DataFrame
    discreto: pd.DataFrame
    cortes: dict[str, list[float]]


def preprocessar(
    disciplina: str = "por",
    caminho: Path | str | None = None,
    remover: tuple[str, ...] = REMOVIDAS,
) -> Preprocessamento:
    """Carrega uma disciplina, remove ``remover``, discretiza as numéricas em tercis e
    codifica as categorias."""
    original = carregar(disciplina, caminho)
    faltantes = valores_faltantes(original)
    if faltantes.any():
        raise ValueError(f"valores faltantes inesperados: {faltantes[faltantes > 0].to_dict()}")
    selecionado = selecionar(original, remover)
    discreto, cortes = discretizar_quantis(selecionado)
    return Preprocessamento(original, selecionado, codificar(discreto), cortes)

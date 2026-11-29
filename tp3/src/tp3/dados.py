"""Carga, seleção e discretização do Breast Cancer Wisconsin (Diagnostic).

O conjunto do Kaggle (``uciml/breast-cancer-wisconsin-data``) é o mesmo WDBC do
UCI distribuído pelo scikit-learn: 569 amostras, 30 atributos contínuos e o
diagnóstico (M = maligno, B = benigno). Os atributos são média (``mean``), erro
padrão (``se``) e pior valor (``worst``) de dez medidas dos núcleos celulares.
"""

from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd
from sklearn.datasets import load_breast_cancer

ALVO = "diagnostico"
CLASSES = ("benigno", "maligno")
FAIXAS = ("baixo", "medio", "alto")

# Medidas dos núcleos, na ordem do conjunto original, com o nome usado na rede.
MEDIDAS: dict[str, str] = {
    "radius": "raio",
    "texture": "textura",
    "perimeter": "perimetro",
    "area": "area",
    "smoothness": "suavidade",
    "compactness": "compacidade",
    "concavity": "concavidade",
    "concave points": "pontos_concavos",
    "symmetry": "simetria",
    "fractal dimension": "dimensao_fractal",
}

# Perímetro e área são funções quase determinísticas do raio; ficam de fora.
REDUNDANTES = ("perimeter", "area")

DESCRICOES: dict[str, str] = {
    "raio": "média das distâncias do centro aos pontos do contorno",
    "textura": "desvio padrão dos tons de cinza",
    "perimetro": "perímetro do contorno",
    "area": "área do núcleo",
    "suavidade": "variação local do raio",
    "compacidade": "perímetro ao quadrado dividido pela área, menos 1",
    "concavidade": "intensidade das porções côncavas do contorno",
    "pontos_concavos": "número de porções côncavas do contorno",
    "simetria": "simetria do núcleo",
    "dimensao_fractal": "aproximação da linha costeira, menos 1",
    ALVO: "diagnóstico do tumor (benigno ou maligno)",
}


def carregar_wdbc(caminho: Path | str | None = None) -> pd.DataFrame:
    """Lê o WDBC com os nomes de coluna do Kaggle (``radius_mean``, ...) e ``diagnosis``.

    Sem ``caminho``, usa a cópia embutida no scikit-learn. Com ``caminho``, lê o
    ``data.csv`` do Kaggle e descarta ``id`` e a coluna vazia ``Unnamed: 32``.
    """
    if caminho is not None:
        df = pd.read_csv(caminho)
        vazias = [c for c in df.columns if df[c].isna().all()]
        return df.drop(columns=["id", *vazias], errors="ignore")

    bunch = load_breast_cancer(as_frame=True)
    renomear = {}
    for coluna in bunch.feature_names:
        if coluna.startswith("mean "):
            renomear[coluna] = coluna_wdbc(coluna.removeprefix("mean "), "mean")
        elif coluna.startswith("worst "):
            renomear[coluna] = coluna_wdbc(coluna.removeprefix("worst "), "worst")
        else:
            renomear[coluna] = coluna_wdbc(coluna.removesuffix(" error"), "se")
    df = bunch.frame.rename(columns=renomear)
    diagnostico = df.pop("target").map({0: "M", 1: "B"})
    df.insert(0, "diagnosis", diagnostico)
    return df


def coluna_wdbc(medida: str, estatistica: str = "mean") -> str:
    """Nome da coluna no formato do Kaggle, ex.: ``concave points_mean``."""
    return f"{medida}_{estatistica}"


def selecionar_variaveis(
    wdbc: pd.DataFrame,
    estatistica: str = "mean",
    excluir: tuple[str, ...] = REDUNDANTES,
) -> pd.DataFrame:
    """Mantém uma estatística de cada medida (menos ``excluir``) e o diagnóstico."""
    colunas = {
        coluna_wdbc(medida, estatistica): nome
        for medida, nome in MEDIDAS.items()
        if medida not in excluir
    }
    df = wdbc[list(colunas)].rename(columns=colunas)
    df[ALVO] = wdbc["diagnosis"].map({"B": "benigno", "M": "maligno"})
    return df


def valores_faltantes(df: pd.DataFrame) -> pd.Series:
    """Quantidade de valores faltantes por coluna."""
    return df.isna().sum()


def discretizar_quantis(
    df: pd.DataFrame,
    rotulos: tuple[str, ...] = FAIXAS,
    ignorar: tuple[str, ...] = (ALVO,),
) -> tuple[pd.DataFrame, dict[str, list[float]]]:
    """Discretiza cada coluna contínua em ``len(rotulos)`` faixas de mesma frequência.

    Retorna as colunas como ``Categorical`` ordenado e os limites das faixas de
    cada variável (``n + 1`` valores, do mínimo ao máximo).
    """
    discreto = pd.DataFrame(index=df.index)
    limites: dict[str, list[float]] = {}
    for coluna in df.columns:
        if coluna in ignorar:
            discreto[coluna] = pd.Categorical(df[coluna])
            continue
        faixas, bordas = pd.qcut(df[coluna], q=len(rotulos), labels=list(rotulos), retbins=True)
        discreto[coluna] = faixas
        limites[coluna] = [float(b) for b in bordas]
    return discreto, limites


@dataclass
class Preprocessamento:
    """Etapas intermediárias do pré-processamento, para inspeção e relatório."""

    wdbc: pd.DataFrame
    selecionado: pd.DataFrame
    discreto: pd.DataFrame
    limites: dict[str, list[float]] = field(default_factory=dict)

    @property
    def variaveis(self) -> list[str]:
        return list(self.discreto.columns)


def preprocessar(caminho: Path | str | None = None) -> Preprocessamento:
    """Carrega o WDBC, seleciona as variáveis e discretiza em três faixas por quantis."""
    wdbc = carregar_wdbc(caminho)
    faltantes = valores_faltantes(wdbc)
    if faltantes.any():
        raise ValueError(f"valores faltantes inesperados: {faltantes[faltantes > 0].to_dict()}")
    selecionado = selecionar_variaveis(wdbc)
    discreto, limites = discretizar_quantis(selecionado)
    return Preprocessamento(wdbc, selecionado, discreto, limites)

"""Exportação de tabelas e figuras para o relatório LaTeX."""

from collections.abc import Callable, Mapping
from pathlib import Path

import pandas as pd
from matplotlib.figure import Figure

_ESCAPES = {"&": r"\&", "%": r"\%", "_": r"\_", "#": r"\#", "$": r"\$"}


def escapar(texto: str) -> str:
    """Escapa os caracteres especiais do LaTeX mais comuns em nomes e rótulos."""
    return "".join(_ESCAPES.get(c, c) for c in texto)


def linhas_latex(
    tabela: pd.DataFrame,
    formatos: Mapping[str, Callable[[object], str]] | None = None,
) -> str:
    """Linhas ``a & b \\\\`` do corpo de um ``tabular``, uma por linha de ``tabela``.

    Sem formato para a coluna, números saem com duas casas e textos são escapados.
    """
    formatos = formatos or {}

    def formatar(coluna: str, valor: object) -> str:
        if coluna in formatos:
            return formatos[coluna](valor)
        if isinstance(valor, float):
            return f"{valor:.2f}"
        return escapar(str(valor))

    linhas = [
        " & ".join(formatar(c, v) for c, v in linha.items()) + r" \\"
        for _, linha in tabela.iterrows()
    ]
    return "\n".join(linhas) + "\n"


def salvar_tabela(
    tabela: pd.DataFrame,
    destino: Path,
    formatos: Mapping[str, Callable[[object], str]] | None = None,
) -> Path:
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(linhas_latex(tabela, formatos), encoding="utf-8")
    return destino


def salvar_figura(figura: Figure, destino: Path) -> Path:
    destino.parent.mkdir(parents=True, exist_ok=True)
    figura.savefig(destino, dpi=200, bbox_inches="tight")
    return destino

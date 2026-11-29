import pandas as pd

from tp3.relatorio import escapar, linhas_latex


def test_escapar():
    assert escapar("pontos_concavos & 10%") == r"pontos\_concavos \& 10\%"


def test_linhas_latex():
    tabela = pd.DataFrame({"nome": ["a_b", "c"], "valor": [1.234, 5.0], "n": [3, 4]})
    linhas = linhas_latex(tabela, {"n": lambda x: f"[{x}]"})
    assert linhas == "a\\_b & 1.23 & [3] \\\\\nc & 5.00 & [4] \\\\\n"

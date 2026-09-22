"""Geracao de tabelas markdown para o saidas.md (sem tabulate)."""

import pandas as pd


def tabela_markdown(df: pd.DataFrame) -> str:
    """Converte um DataFrame em uma tabela markdown (cabecalho + linhas)."""
    raise NotImplementedError

"""P4 -- resposta extrativa, regra de threshold e formatacao de saida (ADR-013/014)."""

import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer


def responder(
    pergunta: str,
    df_chunks: pd.DataFrame,
    vetorizador: TfidfVectorizer,
    matriz_chunks: object,
) -> dict:
    """Busca o chunk top-1 e monta o dict de resposta.

    Retorna dict com: pergunta, resposta, fonte, score, status.
    """
    raise NotImplementedError


def formatar_saida(resposta: dict) -> str:
    """Formata o dict de responder() nos 5 campos do modelo de saida acessivel."""
    raise NotImplementedError

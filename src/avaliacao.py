"""P5 -- avaliacao com o gabarito: Hit@1, Hit@3 e analise de erro (ADR-015)."""

import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer


def avaliar(
    df_gabarito: pd.DataFrame,
    df_chunks: pd.DataFrame,
    vetorizador: TfidfVectorizer,
    matriz_chunks: object,
) -> pd.DataFrame:
    """Roda buscar/responder para cada pergunta do gabarito.

    Retorna tabela com: pergunta_id, doc_esperado, doc_retornado_1, score, status, acerto.
    """
    raise NotImplementedError

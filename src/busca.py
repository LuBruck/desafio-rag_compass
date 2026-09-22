"""P3 -- recuperacao top-k com regra de vigencia (ADR-012)."""

import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer

from src.config import K


def buscar(
    pergunta: str,
    df_chunks: pd.DataFrame,
    vetorizador: TfidfVectorizer,
    matriz_chunks: object,
    k: int = K,
    incluir_revogados: bool = False,
) -> pd.DataFrame:
    """Retorna os k chunks mais similares a pergunta (doc_id, titulo, secao, status, score, texto).

    Filtra status != "vigente" antes do ranqueamento, a menos que incluir_revogados=True.
    """
    raise NotImplementedError

"""P2 -- indexacao TF-IDF dos chunks (ADR-008/009/010 fecham o pre-processamento)."""

import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer


def construir_indice(df_chunks: pd.DataFrame) -> tuple[TfidfVectorizer, object]:
    """Monta o texto indexado a partir de titulo/secao/texto e ajusta o TfidfVectorizer.

    Retorna (vetorizador, matriz_chunks).
    """
    raise NotImplementedError

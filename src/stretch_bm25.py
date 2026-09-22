"""Stretch B -- comparacao TF-IDF vs BM25 com o mesmo analisador (ADR-016)."""

import pandas as pd
from rank_bm25 import BM25Okapi
from sklearn.feature_extraction.text import TfidfVectorizer


def construir_indice_bm25(df_chunks: pd.DataFrame, vetorizador: TfidfVectorizer) -> BM25Okapi:
    """Tokeniza com vetorizador.build_analyzer() e ajusta o BM25Okapi."""
    raise NotImplementedError

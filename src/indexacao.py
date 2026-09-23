"""P2 -- indexacao TF-IDF dos chunks (ADR-008/009/010 fecham o pre-processamento).

"""

import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer

from src.config import STOPWORDS_PT


def _montar_texto_indexado(df_chunks: pd.DataFrame) -> pd.Series:
    """Concatena titulo, secao e texto de cada chunk (ADR-008)."""
    return df_chunks["titulo"] + " " + df_chunks["secao"] + " " + df_chunks["texto"]


def construir_indice(df_chunks: pd.DataFrame) -> tuple[TfidfVectorizer, object]:
    """Monta o texto indexado a partir de titulo/secao/texto e ajusta o TfidfVectorizer.

    Retorna (vetorizador, matriz_chunks).
    """
    texto_indexado = _montar_texto_indexado(df_chunks)
    assert (texto_indexado.str.strip() != "").all(), "ha chunk com texto indexado vazio"

    vetorizador = TfidfVectorizer(
        lowercase=True,
        strip_accents="unicode",
        stop_words=STOPWORDS_PT,
    )
    # ADR-011: fit inclui revogados; filtro de vigencia fica na busca
    matriz_chunks = vetorizador.fit_transform(texto_indexado)

    assert matriz_chunks.shape == (
        len(df_chunks),
        len(vetorizador.vocabulary_),
    ), "forma da matriz TF-IDF nao bate com chunks x vocabulario"

    return vetorizador, matriz_chunks

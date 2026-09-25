"""Stretch B -- comparacao TF-IDF vs BM25 com o mesmo analisador (ADR-016)."""

import pandas as pd
from rank_bm25 import BM25Okapi
from sklearn.feature_extraction.text import TfidfVectorizer

from src.config import K
from src.indexacao import _montar_texto_indexado


def construir_indice_bm25(df_chunks: pd.DataFrame, vetorizador: TfidfVectorizer) -> BM25Okapi:
    """Tokeniza titulo+secao+texto com vetorizador.build_analyzer() e ajusta o BM25Okapi (inclui revogados, ADR-011)."""
    analisador = vetorizador.build_analyzer()
    tokens = [analisador(t) for t in _montar_texto_indexado(df_chunks)]

    assert all(tokens), "ha chunk sem token apos o pre-processamento do analisador"

    bm25 = BM25Okapi(tokens)
    assert bm25.corpus_size == len(df_chunks), "corpus_size do BM25 nao bate com df_chunks"
    return bm25


def buscar_bm25(
    pergunta: str,
    df_chunks: pd.DataFrame,
    vetorizador: TfidfVectorizer,
    bm25: BM25Okapi,
    k: int = K,
    incluir_revogados: bool = False,
) -> pd.DataFrame:
    """Retorna os k chunks com maior score BM25 (doc_id, titulo, secao, status, score, texto).

    Filtra status != "vigente" antes do ranqueamento, a menos que incluir_revogados=True.
    Score bruto do BM25 (sem normalizacao, ADR-016).
    """
    assert len(bm25.doc_len) == len(df_chunks), "indice BM25 e df_chunks desalinhados"

    if incluir_revogados:
        df_candidatos = df_chunks
    else:
        df_candidatos = df_chunks[df_chunks["status"] == "vigente"]

    posicoes = df_candidatos.index.to_numpy()
    tokens_pergunta = vetorizador.build_analyzer()(pergunta)
    scores = bm25.get_scores(tokens_pergunta)[posicoes]

    resultado = df_candidatos.assign(score=scores)
    resultado = resultado.sort_values("score", ascending=False).head(k)

    return resultado[["doc_id", "titulo", "secao", "status", "score", "texto"]].reset_index(drop=True)

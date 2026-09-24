"""P3 -- recuperacao top-k com regra de vigencia (ADR-012)."""

import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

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
    if incluir_revogados:
        df_candidatos = df_chunks
    else:
        df_candidatos = df_chunks[df_chunks["status"] == "vigente"]

    posicoes = df_candidatos.index.to_numpy()
    vetor_pergunta = vetorizador.transform([pergunta])
    scores = cosine_similarity(vetor_pergunta, matriz_chunks[posicoes])[0]

    resultado = df_candidatos.assign(score=scores)
    resultado = resultado.sort_values("score", ascending=False).head(k)

    return resultado[["doc_id", "titulo", "secao", "status", "score", "texto"]].reset_index(drop=True)

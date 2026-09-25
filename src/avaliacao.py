"""P5 -- avaliacao com o gabarito: tabela por pergunta, Hit@1, Hit@3 e Hit@1 por secao (ADR-015)."""

import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer

from src.busca import buscar
from src.resposta import responder
from src.config import K, STATUS_ENCONTRADO, STATUS_NAO_ENCONTRADO


def avaliar(
    df_gabarito: pd.DataFrame,
    df_chunks: pd.DataFrame,
    vetorizador: TfidfVectorizer,
    matriz_chunks: object,
) -> tuple[pd.DataFrame, dict[str, float]]:
    """Roda buscar/responder para cada pergunta do gabarito e calcula Hit@1, Hit@3 e Hit@1 por secao.

    Retorna (df_resultado, metricas). As metricas sao medias sobre as perguntas positivas.
    """
    colunas_esperadas = {"pergunta_id", "pergunta", "doc_esperado", "secao_esperada"}
    assert colunas_esperadas <= set(df_gabarito.columns)

    doc_esperado = df_gabarito["doc_esperado"].str.strip()
    secao_esperada = df_gabarito["secao_esperada"].str.strip()
    positivas = doc_esperado != STATUS_NAO_ENCONTRADO
    assert positivas.any() and (~positivas).any()

    linhas = []
    for pergunta_id, pergunta, esperado, secao_esp, positiva in zip(
        df_gabarito["pergunta_id"], df_gabarito["pergunta"], doc_esperado, secao_esperada, positivas
    ):
        top3 = buscar(pergunta, df_chunks, vetorizador, matriz_chunks, k=K)
        resposta = responder(pergunta, df_chunks, vetorizador, matriz_chunks)
        doc_retornado_1 = resposta["fonte"].split(" | ")[0]

        if resposta["status"] == STATUS_ENCONTRADO:
            assert doc_retornado_1 == top3.iloc[0]["doc_id"]

        hit1 = esperado == top3.iloc[0]["doc_id"]
        hit3 = esperado in set(top3["doc_id"])
        hit1_secao = hit1 and secao_esp == top3.iloc[0]["secao"]
        if positiva:
            acerto = doc_retornado_1 == esperado and resposta["status"] == STATUS_ENCONTRADO
        else:
            acerto = resposta["status"] == STATUS_NAO_ENCONTRADO

        linhas.append(
            {
                "pergunta_id": pergunta_id,
                "doc_esperado": esperado,
                "doc_retornado_1": doc_retornado_1,
                "score": resposta["score"],
                "status": resposta["status"],
                "acerto": acerto,
                "hit@1": hit1,
                "hit@3": hit3,
                "hit@1_secao": hit1_secao,
            }
        )

    df_resultado = pd.DataFrame(
        linhas,
        columns=[
            "pergunta_id",
            "doc_esperado",
            "doc_retornado_1",
            "score",
            "status",
            "acerto",
            "hit@1",
            "hit@3",
            "hit@1_secao",
        ],
    )
    metricas = {
        nome: float(df_resultado.loc[positivas.to_numpy(), nome].mean())
        for nome in ("hit@1", "hit@3", "hit@1_secao")
    }
    return df_resultado, metricas

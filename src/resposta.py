"""P4 -- resposta extrativa, regra de threshold e formatacao de saida (ADR-013/014)."""

from collections.abc import Callable

import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer

from src.busca import buscar
from src.config import (
    FONTE_NENHUMA,
    MARCADOR_SEM_RESPOSTA,
    MSG_NAO_ENCONTRADO,
    STATUS_ENCONTRADO,
    STATUS_NAO_ENCONTRADO,
    THRESHOLD,
)


def _devolver_trecho(pergunta: str, trecho: str) -> str:
    return trecho


def responder(
    pergunta: str,
    df_chunks: pd.DataFrame,
    vetorizador: TfidfVectorizer,
    matriz_chunks: object,
    gerar: Callable[[str, str], str] = _devolver_trecho,
) -> dict:
    """Busca o chunk top-1 vigente e monta o dict de resposta aplicando o THRESHOLD.

    `gerar(pergunta, trecho)` escreve a resposta e só é chamada a partir do THRESHOLD; por
    padrão devolve o próprio trecho. Se o texto trouxer o marcador, vale nao_encontrado.
    Retorna dict com: pergunta, resposta, fonte, score, status.
    """
    assert pergunta.strip(), "pergunta vazia"

    top1 = buscar(pergunta, df_chunks, vetorizador, matriz_chunks, k=1)
    assert len(top1) == 1

    linha = top1.iloc[0]
    score = float(linha["score"])

    texto = MARCADOR_SEM_RESPOSTA
    if score >= THRESHOLD:
        texto = gerar(pergunta, linha["texto"])
        assert texto.strip(), "resposta vazia"

    if MARCADOR_SEM_RESPOSTA not in texto:
        resposta = texto
        fonte = f"{linha['doc_id']} | {linha['titulo']} | Seção: {linha['secao']}"
        status = STATUS_ENCONTRADO
    else:
        resposta = MSG_NAO_ENCONTRADO
        fonte = FONTE_NENHUMA
        status = STATUS_NAO_ENCONTRADO

    return {
        "pergunta": pergunta,
        "resposta": resposta,
        "fonte": fonte,
        "score": score,
        "status": status,
    }


def formatar_saida(resposta: dict) -> str:
    """Formata o dict de responder() nos 5 campos do modelo de saida acessivel."""
    assert set(resposta) == {"pergunta", "resposta", "fonte", "score", "status"}
    assert resposta["status"] in (STATUS_ENCONTRADO, STATUS_NAO_ENCONTRADO)

    return "\n".join(
        [
            f"PERGUNTA: {resposta['pergunta']}",
            f"RESPOSTA: {resposta['resposta']}",
            f"FONTE: {resposta['fonte']}",
            f"SCORE: {resposta['score']:.2f}",
            f"STATUS: {resposta['status']}",
        ]
    )

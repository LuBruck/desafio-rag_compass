"""Lê documentos e os chunks vigentes da zona trusted e monta o df_chunks do assistente."""

import io
from typing import Any

import pandas as pd

CHAVE_DOCUMENTOS = "trusted/documentos/documentos.parquet"
CHAVE_CHUNKS_VIGENTES = "trusted/chunks/status=vigente/chunks.parquet"


def _ler_parquet(cliente_s3: Any, bucket: str, chave: str) -> pd.DataFrame:
    conteudo = cliente_s3.get_object(Bucket=bucket, Key=chave)["Body"].read()
    return pd.read_parquet(io.BytesIO(conteudo), engine="fastparquet")


def ler_chunks(cliente_s3: Any, bucket: str) -> pd.DataFrame:
    """Lê as duas chaves fixas, sem listar o bucket, e devolve o df_chunks."""
    df_docs = _ler_parquet(cliente_s3, bucket, CHAVE_DOCUMENTOS)
    df_vigentes = _ler_parquet(cliente_s3, bucket, CHAVE_CHUNKS_VIGENTES)
    return montar_chunks(df_docs, df_vigentes)


def montar_chunks(df_docs: pd.DataFrame, df_vigentes: pd.DataFrame) -> pd.DataFrame:
    """Junta título e status aos chunks vigentes, com índice de 0 a n-1, que buscar() usa como posição."""
    assert df_docs["doc_id"].is_unique, "doc_id repetido em documentos"
    # São objetos gravados sem transação: uma gravação interrompida os deixa discordantes.
    nos_documentos = set(df_docs.loc[df_docs["status"] == "vigente", "doc_id"])
    nos_chunks = set(df_vigentes["doc_id"])
    assert nos_documentos == nos_chunks, (
        f"vigentes so em documentos: {nos_documentos - nos_chunks}; "
        f"so em chunks: {nos_chunks - nos_documentos}"
    )
    # status vem de documentos, e não do caminho da partição: o filtro de buscar() confere outra fonte.
    df_chunks = df_vigentes.merge(df_docs[["doc_id", "titulo", "status"]], on="doc_id")
    return df_chunks[["doc_id", "titulo", "secao", "status", "texto"]]

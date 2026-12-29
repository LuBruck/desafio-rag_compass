"""Lê as tabelas documentos e chunks da zona trusted e monta o df_chunks do assistente."""

import io
from typing import Any

import pandas as pd

CHAVE_DOCUMENTOS = "trusted/documentos/documentos.parquet"
CHAVES_CHUNKS = {
    status: f"trusted/chunks/status={status}/chunks.parquet" for status in ("vigente", "revogada")
}


def _ler_parquet(cliente_s3: Any, bucket: str, chave: str) -> pd.DataFrame:
    conteudo = cliente_s3.get_object(Bucket=bucket, Key=chave)["Body"].read()
    return pd.read_parquet(io.BytesIO(conteudo), engine="fastparquet")


def ler_chunks(cliente_s3: Any, bucket: str) -> pd.DataFrame:
    """Lê as três chaves fixas, sem listar o bucket, e devolve o df_chunks."""
    df_docs = _ler_parquet(cliente_s3, bucket, CHAVE_DOCUMENTOS)
    chunks_por_status = {
        status: _ler_parquet(cliente_s3, bucket, chave) for status, chave in CHAVES_CHUNKS.items()
    }
    return montar_chunks(df_docs, chunks_por_status)


def montar_chunks(
    df_docs: pd.DataFrame, chunks_por_status: dict[str, pd.DataFrame]
) -> pd.DataFrame:
    """Junta as partições e devolve doc_id, titulo, secao, status e texto, com índice de 0 a n-1."""
    assert df_docs["doc_id"].is_unique, "doc_id repetido em documentos"
    # status vem do caminho da partição, não está no arquivo; buscar() usa o índice como posição.
    df_chunks = pd.concat(
        [df.assign(status=status) for status, df in chunks_por_status.items()], ignore_index=True
    )
    # São três objetos gravados sem transação: uma gravação interrompida os deixa discordantes.
    nos_documentos = set(zip(df_docs["doc_id"], df_docs["status"]))
    nos_chunks = set(zip(df_chunks["doc_id"], df_chunks["status"]))
    assert nos_documentos == nos_chunks, (
        f"so em documentos: {nos_documentos - nos_chunks}; so em chunks: {nos_chunks - nos_documentos}"
    )
    df_chunks["titulo"] = df_chunks["doc_id"].map(dict(zip(df_docs["doc_id"], df_docs["titulo"])))
    return df_chunks[["doc_id", "titulo", "secao", "status", "texto"]]

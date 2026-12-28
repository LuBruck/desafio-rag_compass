"""Lógica pura da transformação: gera os Parquet de documentos e chunks a partir da zona raw."""

import io
from datetime import date
from typing import NamedTuple

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from chunking import gerar_chunks

# Partições registradas no Terraform: um status fora daqui sumiria das consultas.
STATUS_CONHECIDOS = ("vigente", "revogada")

SCHEMA_DOCUMENTOS = pa.schema([
    ("doc_id", pa.string()),
    ("titulo", pa.string()),
    ("area_responsavel", pa.string()),
    ("vigencia_inicio", pa.date32()),
    ("versao", pa.string()),
    ("status", pa.string()),
    ("arquivo", pa.string()),
])
SCHEMA_CHUNKS = pa.schema([("doc_id", pa.string()), ("secao", pa.string()), ("texto", pa.string())])


class Objeto(NamedTuple):
    """Conteúdo de um Parquet e o número de linhas que ele guarda."""

    conteudo: bytes
    linhas: int


def _serializar(df: pd.DataFrame, schema: pa.Schema) -> Objeto:
    saida = io.BytesIO()
    pq.write_table(pa.Table.from_pandas(df, schema=schema, preserve_index=False), saida)
    return Objeto(saida.getvalue(), len(df))


def gerar_objetos(csv_metadados: bytes, documentos: dict[str, bytes]) -> dict[str, Objeto]:
    """Valida a origem e devolve os três objetos da zona trusted, indexados pela chave.

    `documentos` associa o nome de cada arquivo ao seu conteúdo.
    """
    df_docs = pd.read_csv(io.BytesIO(csv_metadados), dtype=str)

    colunas = list(df_docs.columns)
    assert colunas == SCHEMA_DOCUMENTOS.names, f"colunas inesperadas: {colunas}"
    inesperados = set(df_docs["status"]) - set(STATUS_CONHECIDOS)
    assert not inesperados, f"status inesperado: {inesperados}"
    for coluna in ("doc_id", "arquivo"):
        repetidos = set(df_docs.loc[df_docs[coluna].duplicated(), coluna])
        assert not repetidos, f"{coluna} repetido: {repetidos}"
    no_csv, na_pasta = set(df_docs["arquivo"]), set(documentos)
    assert no_csv == na_pasta, f"so no CSV: {no_csv - na_pasta}; so na pasta: {na_pasta - no_csv}"

    vigencias, textos = [], []
    for arquivo, vigencia in zip(df_docs["arquivo"], df_docs["vigencia_inicio"]):
        try:
            # fromisoformat também falha com data vazia, que pd.to_datetime deixaria passar.
            vigencias.append(date.fromisoformat(vigencia))
            # Mesmo texto do assistente local, que converte o fim de linha ao ler do disco.
            textos.append(documentos[arquivo].decode("utf-8").replace("\r\n", "\n"))
        except (TypeError, ValueError) as erro:
            raise ValueError(f"{arquivo}: {erro}") from erro
    df_docs["vigencia_inicio"] = vigencias
    df_chunks = gerar_chunks(df_docs.assign(texto=textos))

    objetos = {"trusted/documentos/documentos.parquet": _serializar(df_docs, SCHEMA_DOCUMENTOS)}
    for status in STATUS_CONHECIDOS:
        do_status = df_chunks.loc[df_chunks["status"] == status, SCHEMA_CHUNKS.names]
        chave = f"trusted/chunks/status={status}/chunks.parquet"
        objetos[chave] = _serializar(do_status, SCHEMA_CHUNKS)
    return objetos

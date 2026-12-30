"""Transformação: lê raw/ do data lake e grava as tabelas em Parquet na zona trusted."""

import json
import logging
import os
from typing import Any

import boto3

from tabelas import gerar_objetos

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

CHAVE_METADADOS = "raw/metadados.csv"
# A política da role só permite listar exatamente este prefixo.
PREFIXO_CORPUS = "raw/corpus/"


def ler_objeto(cliente_s3: Any, bucket: str, chave: str) -> bytes:
    """Devolve o conteúdo de um objeto do bucket."""
    return cliente_s3.get_object(Bucket=bucket, Key=chave)["Body"].read()


def ler_documentos(cliente_s3: Any, bucket: str) -> dict[str, bytes]:
    """Devolve o conteúdo de cada .md de raw/corpus/, indexado pelo nome do arquivo."""
    paginas = cliente_s3.get_paginator("list_objects_v2").paginate(
        Bucket=bucket, Prefix=PREFIXO_CORPUS
    )
    return {
        item["Key"].removeprefix(PREFIXO_CORPUS): ler_objeto(cliente_s3, bucket, item["Key"])
        for pagina in paginas
        for item in pagina.get("Contents", [])
        if item["Key"].endswith(".md")
    }


def handler(evento: dict[str, Any], contexto: object) -> dict[str, int]:
    """Ponto de entrada da Lambda: reconstrói as tabelas do bucket da variável BUCKET.

    Devolve o número de linhas gravadas em cada chave.
    """
    bucket = os.environ["BUCKET"]
    cliente_s3 = boto3.client("s3")
    csv_metadados = ler_objeto(cliente_s3, bucket, CHAVE_METADADOS)
    objetos = gerar_objetos(csv_metadados, ler_documentos(cliente_s3, bucket))

    for chave, objeto in objetos.items():
        linha = {"chave": chave, "linhas": objeto.linhas, "tamanho_bytes": len(objeto.conteudo)}
        try:
            cliente_s3.put_object(Bucket=bucket, Key=chave, Body=objeto.conteudo)
        except Exception:
            # As chaves anteriores já foram gravadas: o log mostra onde a execução parou.
            logger.exception(json.dumps(linha | {"situacao": "falhou"}, ensure_ascii=False))
            raise
        logger.info(json.dumps(linha, ensure_ascii=False))
    return {chave: objeto.linhas for chave, objeto in objetos.items()}

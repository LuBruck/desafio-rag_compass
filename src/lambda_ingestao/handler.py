"""Ingestão por evento: registra em controle/ e no CloudWatch cada arquivo que chega a raw/."""

import json
import logging
import os
from typing import Any

import boto3
from botocore.exceptions import ClientError

from registro import extrair_registros, montar_chave_registro

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)


def gravar_registro(
    cliente_s3: Any, bucket: str, chave_registro: str, registro: dict[str, Any]
) -> str:
    """Grava o registro só se ainda não existir; devolve a situação."""
    try:
        cliente_s3.put_object(
            Bucket=bucket,
            Key=chave_registro,
            Body=json.dumps(registro, ensure_ascii=False).encode("utf-8"),
            IfNoneMatch="*",
        )
    except ClientError as erro:
        if erro.response["Error"]["Code"] != "PreconditionFailed":
            raise
        return "ja_processado"
    return "registrado"


def handler(evento: dict[str, Any], contexto: object) -> None:
    """Ponto de entrada da Lambda: registra cada arquivo do evento no bucket da variável BUCKET."""
    bucket = os.environ["BUCKET"]
    cliente_s3 = boto3.client("s3")
    for registro in extrair_registros(evento):
        chave_registro = montar_chave_registro(registro["chave"], registro["etag"])
        try:
            situacao = gravar_registro(cliente_s3, bucket, chave_registro, registro)
        except Exception:
            # O erro do S3 não garante o nome do arquivo, necessário para saber o que reenviar.
            logger.exception(json.dumps(registro | {"situacao": "falhou"}, ensure_ascii=False))
            raise
        linha = registro | {"chave_registro": chave_registro, "situacao": situacao}
        logger.info(json.dumps(linha, ensure_ascii=False))

"""Teste de acesso negado: confere, de dentro da Lambda, o que a role permite e o que nega."""

import json
import logging
import os
from collections.abc import Callable
from typing import Any

import boto3
from botocore.exceptions import ClientError

CHAVE_REGISTRO = "trusted/controle/ingestao/teste-acesso-negado.json"
CHAVE_LEITURA_PROIBIDA = "raw/teste-acesso-negado/objeto-existente.txt"
CHAVE_ESCRITA_PROIBIDA = "raw/teste-acesso-negado/escrita-proibida.txt"

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)


def classificar_erro(codigo: str) -> str:
    """Só AccessDenied conta como negado; outro código não prova nada sobre a permissão."""
    return "negado" if codigo == "AccessDenied" else "erro"


def executar_chamada(
    acao: str, chave: str, esperado: str, chamada: Callable[[], object]
) -> dict[str, str | None]:
    """Executa a chamada e registra o que foi obtido em comparação com o esperado."""
    obtido, codigo_erro, mensagem = "permitido", None, None
    try:
        chamada()
    except ClientError as erro:
        codigo_erro = erro.response["Error"]["Code"]
        mensagem = erro.response["Error"].get("Message")
        obtido = classificar_erro(codigo_erro)
    return {
        "acao": acao,
        "chave": chave,
        "esperado": esperado,
        "obtido": obtido,
        "codigo_erro": codigo_erro,
        "mensagem": mensagem,
    }


def testar_permissoes(cliente_s3: Any, bucket: str) -> dict[str, Any]:
    """Faz uma chamada permitida e duas proibidas; aprova só se as três saírem como esperado."""
    chamadas = [
        executar_chamada(
            "s3:PutObject",
            CHAVE_REGISTRO,
            "permitido",
            lambda: cliente_s3.put_object(
                Bucket=bucket, Key=CHAVE_REGISTRO, Body=b'{"teste": "acesso negado"}'
            ),
        ),
        executar_chamada(
            "s3:GetObject",
            CHAVE_LEITURA_PROIBIDA,
            "negado",
            lambda: cliente_s3.get_object(Bucket=bucket, Key=CHAVE_LEITURA_PROIBIDA),
        ),
        executar_chamada(
            "s3:PutObject",
            CHAVE_ESCRITA_PROIBIDA,
            "negado",
            lambda: cliente_s3.put_object(
                Bucket=bucket, Key=CHAVE_ESCRITA_PROIBIDA, Body=b"escrita indevida"
            ),
        ),
    ]
    aprovado = all(chamada["obtido"] == chamada["esperado"] for chamada in chamadas)
    return {"resultado_geral": "aprovado" if aprovado else "reprovado", "chamadas": chamadas}


def handler(evento: dict[str, Any], contexto: object) -> dict[str, Any]:
    """Ponto de entrada da Lambda: roda o teste no bucket da variável BUCKET e registra em log."""
    resultado = testar_permissoes(boto3.client("s3"), os.environ["BUCKET"])
    for chamada in resultado["chamadas"]:
        logger.info(json.dumps(chamada, ensure_ascii=False))
    logger.info(json.dumps({"resultado_geral": resultado["resultado_geral"]}, ensure_ascii=False))
    return resultado

"""Assistente na Lambda: lê trusted/, busca o trecho e responde na versão extrativa ou gerada."""

import json
import logging
import os
import time
from typing import Any

import boto3

from src.indexacao import construir_indice
from src.lambda_assistente.geracao import gerar_resposta
from src.lambda_assistente.leitura import ler_chunks
from src.resposta import formatar_saida, responder

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

VERSOES = ("extrativa", "gerada")

_primeira_execucao = True


def _milissegundos(inicio: float) -> int:
    return round((time.perf_counter() - inicio) * 1000)


def handler(evento: dict[str, Any], contexto: object) -> dict[str, Any]:
    """Recebe `pergunta` e `versao` e devolve a saída de cinco campos e as medidas da chamada."""
    global _primeira_execucao
    inicio = time.perf_counter()
    primeira_execucao, _primeira_execucao = _primeira_execucao, False

    pergunta, versao = evento.get("pergunta"), evento.get("versao")
    assert isinstance(pergunta, str) and pergunta.strip(), "pergunta vazia"
    assert pergunta.splitlines() == [pergunta], "pergunta com quebra de linha"
    assert versao in VERSOES, f"versao deve ser uma de {VERSOES}"
    bucket, modelo_id = os.environ["BUCKET"], os.environ["MODELO_ID"]
    guardrail_id, guardrail_versao = os.environ["GUARDRAIL_ID"], os.environ["GUARDRAIL_VERSAO"]

    medidas = {
        "tokens_entrada": 0,
        "tokens_saida": 0,
        "latencia_modelo_ms": None,
        "guardrail_interveio": False,
    }

    def gerar(pergunta: str, trecho: str) -> str:
        cliente_bedrock = boto3.client("bedrock-runtime")
        texto, do_modelo = gerar_resposta(
            cliente_bedrock, modelo_id, guardrail_id, guardrail_versao, pergunta, trecho
        )
        medidas.update(do_modelo)
        return texto

    cliente_s3 = boto3.client("s3")
    inicio_leitura = time.perf_counter()
    df_chunks = ler_chunks(cliente_s3, bucket)
    medidas["latencia_leitura_ms"] = _milissegundos(inicio_leitura)

    inicio_indice = time.perf_counter()
    vetorizador, matriz_chunks = construir_indice(df_chunks)
    medidas["latencia_indice_ms"] = _milissegundos(inicio_indice)

    opcoes = {"gerar": gerar} if versao == "gerada" else {}
    resposta = responder(pergunta, df_chunks, vetorizador, matriz_chunks, **opcoes)
    saida = formatar_saida(resposta)

    medidas["latencia_total_ms"] = _milissegundos(inicio)
    medidas["primeira_execucao"] = primeira_execucao
    # Nunca a pergunta nem a resposta no log.
    logger.info(json.dumps(medidas | {"versao": versao, "status": resposta["status"]}))
    return {"saida": saida, "medidas": medidas}

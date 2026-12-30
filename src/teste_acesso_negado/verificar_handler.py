"""Verifica o handler com um S3 simulado, sem AWS nem boto3 instalado.

Uso, na raiz do projeto: python3 src/teste_acesso_negado/verificar_handler.py
"""

import json
import os
import sys
import types
from typing import Any


class ClientErrorFalso(Exception):
    """Imita o ClientError do botocore, que não é dependência do projeto."""

    def __init__(self, codigo: str) -> None:
        self.response = {"Error": {"Code": codigo, "Message": f"mensagem {codigo}"}}


boto3_falso = types.ModuleType("boto3")
excecoes_falsas = types.ModuleType("botocore.exceptions")
excecoes_falsas.ClientError = ClientErrorFalso
sys.modules.update({
    "boto3": boto3_falso,
    "botocore": types.ModuleType("botocore"),
    "botocore.exceptions": excecoes_falsas,
})

import handler  # noqa: E402  (depende dos módulos falsos acima)

CAMPOS = {"acao", "chave", "esperado", "obtido", "codigo_erro", "mensagem"}
LEITURA_PROIBIDA = ("get", handler.CHAVE_LEITURA_PROIBIDA)
ESCRITA_PROIBIDA = ("put", handler.CHAVE_ESCRITA_PROIBIDA)
REGISTRO = ("put", handler.CHAVE_REGISTRO)


class S3Falso:
    """Cliente S3 que falha com o código de erro definido para cada operação e chave."""

    def __init__(self, erros: dict[tuple[str, str], str]) -> None:
        self.erros = erros

    def _responder(self, operacao: str, chave: str) -> dict[str, Any]:
        if (operacao, chave) in self.erros:
            raise ClientErrorFalso(self.erros[operacao, chave])
        return {}

    def put_object(self, Bucket: str, Key: str, Body: bytes) -> dict[str, Any]:
        return self._responder("put", Key)

    def get_object(self, Bucket: str, Key: str) -> dict[str, Any]:
        return self._responder("get", Key)


def verificar_cenarios() -> None:
    """Só o cenário com as três respostas esperadas pode ser aprovado."""
    negados = {LEITURA_PROIBIDA: "AccessDenied", ESCRITA_PROIBIDA: "AccessDenied"}
    cenarios = [
        ("política correta", negados, "aprovado", ["permitido", "negado", "negado"]),
        ("objeto inexistente não conta como negado", negados | {LEITURA_PROIBIDA: "NoSuchKey"},
         "reprovado", ["permitido", "erro", "negado"]),
        ("escrita em raw/ permitida", {LEITURA_PROIBIDA: "AccessDenied"},
         "reprovado", ["permitido", "negado", "permitido"]),
        ("registro negado", negados | {REGISTRO: "AccessDenied"},
         "reprovado", ["negado", "negado", "negado"]),
    ]
    for nome, erros, geral, obtidos in cenarios:
        resultado = handler.testar_permissoes(S3Falso(erros), "simulado")
        assert resultado["resultado_geral"] == geral, (nome, resultado)
        assert [c["obtido"] for c in resultado["chamadas"]] == obtidos, (nome, resultado)
        assert all(set(c) == CAMPOS for c in resultado["chamadas"]), (nome, resultado)
        json.dumps(resultado)
        print(f"ok: {nome} -> {geral}")


def verificar_falha_sem_bucket() -> None:
    """Sem a variável BUCKET, a função precisa falhar em vez de usar um valor padrão."""
    boto3_falso.client = lambda servico: S3Falso({})
    os.environ.pop("BUCKET", None)
    try:
        handler.handler({}, None)
    except KeyError:
        print("ok: sem BUCKET -> falha")
    else:
        raise AssertionError("o handler não falhou sem BUCKET")


if __name__ == "__main__":
    verificar_cenarios()
    verificar_falha_sem_bucket()

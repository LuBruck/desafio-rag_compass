"""Verifica o handler com um S3 simulado, sem AWS nem boto3 instalado.

Uso, na raiz do projeto: python3 src/lambda_ingestao/verificar_ingestao.py
"""

import json
import logging
import os
import sys
import types
from typing import Any
from urllib.parse import quote_plus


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


class S3Falso:
    """Guarda os objetos em memória e imita a escrita condicional do S3."""

    def __init__(self, erro: str | None = None) -> None:
        self.objetos: dict[str, bytes] = {}
        self.erro = erro

    # IfNoneMatch sem valor padrão: se o handler esquecer o parâmetro, a verificação quebra.
    def put_object(self, Bucket: str, Key: str, Body: bytes, IfNoneMatch: str) -> dict[str, Any]:
        if self.erro:
            raise ClientErrorFalso(self.erro)
        if IfNoneMatch == "*" and Key in self.objetos:
            raise ClientErrorFalso("PreconditionFailed")
        self.objetos[Key] = Body
        return {}


class Captura(logging.Handler):
    """Guarda as linhas escritas pelo logger do handler."""

    def __init__(self) -> None:
        super().__init__()
        self.linhas: list[dict[str, Any]] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.linhas.append(json.loads(record.getMessage()))


captura = Captura()
handler.logger.addHandler(captura)


def enviar(
    s3: S3Falso, chave: str, etag: str = "abc", hora: str = "2026-12-27T12:00:00.000Z"
) -> list[dict[str, Any]]:
    """Chama o handler com um evento de um arquivo e devolve as linhas de log geradas."""
    boto3_falso.client = lambda servico: s3
    captura.linhas.clear()
    objeto = {"key": quote_plus(chave, safe="/"), "size": 10, "eTag": etag}
    handler.handler({"Records": [{"eventTime": hora, "s3": {"object": objeto}}]}, None)
    return list(captura.linhas)


def verificar_reenvio_e_versoes() -> None:
    """Primeiro envio registra; reenvio não altera; conteúdo novo gera outro registro."""
    s3 = S3Falso()
    chave_registro = "controle/ingestao/metadados.csv/abc.json"
    esperado = {
        "chave": "raw/metadados.csv",
        "tamanho_bytes": 10,
        "data_hora_evento": "2026-12-27T12:00:00.000Z",
        "etag": "abc",
    }

    linhas = enviar(s3, "raw/metadados.csv")
    assert list(s3.objetos) == [chave_registro], s3.objetos
    assert json.loads(s3.objetos[chave_registro]) == esperado, s3.objetos
    assert linhas == [esperado | {"chave_registro": chave_registro, "situacao": "registrado"}], linhas
    print("ok: primeiro envio -> registrado")

    linhas = enviar(s3, "raw/metadados.csv", hora="2026-12-28T08:00:00.000Z")
    assert list(s3.objetos) == [chave_registro], s3.objetos
    assert json.loads(s3.objetos[chave_registro]) == esperado, s3.objetos
    assert [linha["situacao"] for linha in linhas] == ["ja_processado"], linhas
    print("ok: reenvio -> ja_processado, registro original mantido")

    enviar(s3, "raw/metadados.csv", etag="def")
    assert len(s3.objetos) == 2, s3.objetos
    print("ok: outro etag -> segundo registro")


def verificar_caminhos() -> None:
    """A pasta faz parte da chave do registro, e a chave do evento chega decodificada."""
    s3 = S3Falso()
    enviar(s3, "raw/a.md")
    enviar(s3, "raw/corpus/a.md")
    assert len(s3.objetos) == 2, s3.objetos
    print("ok: mesmo nome em pastas diferentes -> dois registros")

    s3 = S3Falso()
    linhas = enviar(s3, "raw/corpus/Política nova.md")
    chave_registro = "controle/ingestao/corpus/Política nova.md/abc.json"
    assert list(s3.objetos) == [chave_registro], s3.objetos
    assert linhas[0]["chave"] == "raw/corpus/Política nova.md", linhas
    assert json.loads(s3.objetos[chave_registro])["chave"] == linhas[0]["chave"], s3.objetos
    print("ok: chave com espaço e acento -> decodificada")


def verificar_falhas() -> None:
    """Erro diferente de 412 derruba a execução, e a falta de BUCKET também."""
    for codigo in ("AccessDenied", "ConditionalRequestConflict"):
        try:
            enviar(S3Falso(codigo), "raw/a.md")
        except ClientErrorFalso as erro:
            assert erro.response["Error"]["Code"] == codigo, erro
            assert [(linha["chave"], linha["situacao"]) for linha in captura.linhas] == [
                ("raw/a.md", "falhou")
            ], captura.linhas
        else:
            raise AssertionError(f"o handler engoliu {codigo}")
    print("ok: AccessDenied e ConditionalRequestConflict -> propagados, com o arquivo no log")

    s3 = S3Falso()
    try:
        enviar(s3, "controle/ingestao/a.md/abc.json")
    except AssertionError:
        assert not s3.objetos, s3.objetos
    else:
        raise RuntimeError("o handler aceitou chave fora de raw/")
    print("ok: chave fora de raw/ -> falha sem gravar")

    del os.environ["BUCKET"]
    try:
        enviar(S3Falso(), "raw/a.md")
    except KeyError:
        print("ok: sem BUCKET -> falha")
    else:
        raise AssertionError("o handler não falhou sem BUCKET")


if __name__ == "__main__":
    os.environ["BUCKET"] = "simulado"
    verificar_reenvio_e_versoes()
    verificar_caminhos()
    verificar_falhas()

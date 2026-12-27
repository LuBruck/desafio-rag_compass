"""Lógica pura da ingestão: interpreta o evento do S3 e monta a chave do registro."""

from typing import Any
from urllib.parse import unquote_plus


def extrair_registros(evento: dict[str, Any]) -> list[dict[str, Any]]:
    """Devolve os metadados de cada item de Records, com a chave do objeto decodificada."""
    return [
        {
            "chave": unquote_plus(item["s3"]["object"]["key"]),
            "tamanho_bytes": item["s3"]["object"]["size"],
            "data_hora_evento": item["eventTime"],
            "etag": item["s3"]["object"]["eTag"],
        }
        for item in evento["Records"]
    ]


def montar_chave_registro(chave: str, etag: str) -> str:
    """Caminho dentro de raw/ mais o etag: um registro por conteúdo de cada arquivo."""
    # Um registro em controle/ tratado como arquivo novo geraria outro, em loop.
    assert chave.startswith("raw/"), f"chave fora de raw/: {chave}"
    return f"controle/ingestao/{chave.removeprefix('raw/')}/{etag}.json"

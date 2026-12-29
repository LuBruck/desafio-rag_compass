"""Verifica o handler com os Insumos reais e um S3 simulado, sem AWS nem boto3 instalado.

Uso, na raiz do projeto:
uv run --with pandas==3.1.2 --with pyarrow==24.0.0 python -B src/lambda_transformacao/verificar_transformacao.py
"""

import io
import json
import logging
import os
import sys
import types
from collections.abc import Iterator
from datetime import date
from pathlib import Path
from typing import Any

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

RAIZ = Path(__file__).resolve().parents[2]
# No fim do caminho, para nenhum módulo de src/ encobrir uma biblioteca.
sys.path += [str(RAIZ / "src"), str(RAIZ)]

boto3_falso = types.ModuleType("boto3")
sys.modules["boto3"] = boto3_falso

import handler  # noqa: E402  (depende do módulo falso acima)
from chunking import gerar_chunks  # noqa: E402
from src.carregamento import carregar_documentos  # noqa: E402
from src.lambda_assistente.leitura import ler_chunks  # noqa: E402

DOCUMENTOS = "trusted/documentos/documentos.parquet"
VIGENTES = "trusted/chunks/status=vigente/chunks.parquet"
REVOGADOS = "trusted/chunks/status=revogada/chunks.parquet"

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


class S3Falso:
    """Guarda origem e gravações em memória, separadas."""

    def __init__(self, origem: dict[str, bytes]) -> None:
        self.origem = origem
        self.gravados: dict[str, bytes] = {}

    def get_object(self, Bucket: str, Key: str) -> dict[str, Any]:
        return {"Body": io.BytesIO(self.origem[Key])}

    def get_paginator(self, operacao: str) -> "S3Falso":
        assert operacao == "list_objects_v2", operacao
        return self

    def paginate(self, Bucket: str, Prefix: str) -> Iterator[dict[str, Any]]:
        assert Prefix == "raw/corpus/", Prefix
        chaves = sorted(chave for chave in self.origem if chave.startswith(Prefix))
        for inicio in range(0, len(chaves), 5):
            yield {"Contents": [{"Key": chave} for chave in chaves[inicio : inicio + 5]]}

    def put_object(self, Bucket: str, Key: str, Body: bytes) -> dict[str, Any]:
        self.gravados[Key] = Body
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


def montar_origem() -> dict[str, bytes]:
    """Zona raw com os Insumos reais, o marcador da pasta e um arquivo que não é .md."""
    origem = {
        "raw/metadados.csv": (RAIZ / "Insumos/metadados.csv").read_bytes(),
        "raw/corpus/": b"",
        "raw/corpus/notas.txt": b"ignorar",
    }
    for caminho in (RAIZ / "Insumos/corpus").glob("*.md"):
        origem[f"raw/corpus/{caminho.name}"] = caminho.read_bytes()
    return origem


def executar(s3: S3Falso) -> dict[str, int]:
    """Chama o handler sobre o S3 simulado."""
    boto3_falso.client = lambda servico: s3
    captura.linhas.clear()
    return handler.handler({}, None)


def ler_tabela(conteudo: bytes) -> pa.Table:
    """Lê de memória: por caminho, o pyarrow deduziria a partição."""
    return pq.read_table(io.BytesIO(conteudo))


def verificar_insumos_reais() -> S3Falso:
    """Três chaves, contagens esperadas e log coerente com o retorno."""
    s3 = S3Falso(montar_origem())
    retorno = executar(s3)
    esperado = {DOCUMENTOS: 12, VIGENTES: 43, REVOGADOS: 3}
    assert retorno == esperado, retorno
    assert set(s3.gravados) == set(esperado), list(s3.gravados)
    assert {c: ler_tabela(b).num_rows for c, b in s3.gravados.items()} == esperado
    assert captura.linhas == [
        {"chave": chave, "linhas": linhas, "tamanho_bytes": len(s3.gravados[chave])}
        for chave, linhas in esperado.items()
    ], captura.linhas
    print("ok: Insumos reais -> três chaves com 12, 43 e 3 linhas")
    return s3


def verificar_schemas(s3: S3Falso) -> None:
    """Schemas do Design, sem coluna de partição, com versão texto e vigência data."""
    documentos = ler_tabela(s3.gravados[DOCUMENTOS])
    assert documentos.schema.remove_metadata() == SCHEMA_DOCUMENTOS, documentos.schema
    for chave in (VIGENTES, REVOGADOS):
        schema = ler_tabela(s3.gravados[chave]).schema.remove_metadata()
        assert schema == SCHEMA_CHUNKS, schema
    pol_002 = next(d for d in documentos.to_pylist() if d["doc_id"] == "POL-002")
    assert pol_002["versao"] == "3.1", pol_002
    assert isinstance(pol_002["vigencia_inicio"], date), pol_002
    print("ok: schemas iguais ao Design; chunks sem status; versao texto e vigencia data")


def verificar_chunks(s3: S3Falso) -> None:
    """Mesmos chunks do assistente local, com fim de linha \\n ou \\r\\n."""
    df_docs = pd.read_csv(RAIZ / "Insumos/metadados.csv", dtype=str)
    df_docs["texto"] = [
        (RAIZ / "Insumos/corpus" / a).read_text(encoding="utf-8") for a in df_docs["arquivo"]
    ]
    df_chunks = gerar_chunks(df_docs)

    origem_crlf = {
        chave: conteudo.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
        if chave.endswith(".md")
        else conteudo
        for chave, conteudo in montar_origem().items()
    }
    s3_crlf = S3Falso(origem_crlf)
    executar(s3_crlf)

    for chave, status in ((VIGENTES, "vigente"), (REVOGADOS, "revogada")):
        esperado = df_chunks.loc[df_chunks["status"] == status, SCHEMA_CHUNKS.names]
        for simulado in (s3, s3_crlf):
            obtido = ler_tabela(simulado.gravados[chave]).to_pylist()
            assert obtido == esperado.to_dict("records"), chave
    print("ok: chunks iguais aos do assistente local, também com \\r\\n")


def verificar_reexecucao(s3: S3Falso) -> None:
    """Rodar de novo reescreve as mesmas chaves com o mesmo conteúdo."""
    antes = {chave: ler_tabela(conteudo) for chave, conteudo in s3.gravados.items()}
    executar(s3)
    assert set(s3.gravados) == set(antes), list(s3.gravados)
    assert all(ler_tabela(s3.gravados[chave]).equals(tabela) for chave, tabela in antes.items())
    print("ok: duas execuções -> mesmas chaves e mesmo conteúdo")


def verificar_sem_revogados() -> None:
    """A partição revogada é sobrescrita mesmo sem linhas."""
    origem = montar_origem()
    origem["raw/metadados.csv"] = origem["raw/metadados.csv"].replace(b"revogada", b"vigente")
    s3 = S3Falso(origem)
    retorno = executar(s3)
    assert retorno == {DOCUMENTOS: 12, VIGENTES: 46, REVOGADOS: 0}, retorno
    revogados = ler_tabela(s3.gravados[REVOGADOS])
    assert revogados.num_rows == 0, revogados.num_rows
    assert revogados.schema.remove_metadata() == SCHEMA_CHUNKS, revogados.schema
    print("ok: tudo vigente -> partição revogada com zero linhas e mesmo schema")


def verificar_falhas() -> None:
    """Origem inválida derruba a execução antes de qualquer gravação."""
    csv = montar_origem()["raw/metadados.csv"]
    revogada = next(linha for linha in csv.splitlines() if b",revogada," in linha).split(b",")
    primeiro_md = next(c for c in montar_origem() if c.endswith(".md"))

    def sem_documento(origem: dict[str, bytes]) -> None:
        del origem[primeiro_md]

    def corromper_documento(origem: dict[str, bytes]) -> None:
        origem[primeiro_md] = b"## Secao\n\xff"

    def documento_a_mais(origem: dict[str, bytes]) -> None:
        origem["raw/corpus/sem_metadados.md"] = b"## Secao\nTexto"

    def repetir_revogada(doc_id: bytes, arquivo: bytes) -> Any:
        """Repete a linha da política revogada como vigente, com o doc_id e o arquivo dados."""
        linha = b",".join([doc_id, b"Titulo,Area,2026-01-01,1.0,vigente", arquivo])
        return lambda origem: origem.update({"raw/metadados.csv": csv.rstrip() + b"\r\n" + linha})

    def secao_repetida(origem: dict[str, bytes]) -> None:
        origem["raw/corpus/POL-006_reembolso.md"] = b"## Pagamento\nUm\n## Pagamento\nDois"

    def trocar_csv(antes: bytes, depois: bytes) -> Any:
        assert antes in csv, antes
        return lambda origem: origem.update({"raw/metadados.csv": csv.replace(antes, depois, 1)})

    cenarios = [
        ("status desconhecido", trocar_csv(b"revogada", b"revogado"), AssertionError, "revogado"),
        ("coluna faltante", trocar_csv(b"area_responsavel", b"area"), AssertionError, "colunas"),
        ("data inválida", trocar_csv(b"2026-01-01", b"2026-13-01"), ValueError, ".md: month"),
        ("data vazia", trocar_csv(b"2026-01-01", b""), AssertionError, "vigencia_inicio vazio"),
        ("documento fora de UTF-8", corromper_documento, ValueError, Path(primeiro_md).name),
        ("arquivo ausente na pasta", sem_documento, AssertionError, "so no CSV"),
        ("arquivo ausente no CSV", documento_a_mais, AssertionError, "sem_metadados.md"),
        ("doc_id repetido", repetir_revogada(revogada[0], b"outro.md"), AssertionError, "doc_id repetido"),
        ("arquivo repetido", repetir_revogada(b"POL-999", revogada[-1]), AssertionError, "arquivo repetido"),
        (
            "area_responsavel vazia",
            trocar_csv(b"Financeiro", b""),
            AssertionError,
            "area_responsavel vazio: ['POL-006_reembolso.md']",
        ),
        (
            "titulo vazio",
            trocar_csv("Política de Férias".encode(), b""),
            AssertionError,
            "titulo vazio: ['POL-002_ferias.md']",
        ),
        (
            "titulo só com espaços",
            trocar_csv("Política de Férias".encode(), b"   "),
            AssertionError,
            "titulo vazio: ['POL-002_ferias.md']",
        ),
        ("arquivo vazio", trocar_csv(b"POL-006_reembolso.md", b""), AssertionError, "arquivo vazio: ['POL-006']"),
        ("seção repetida", secao_repetida, AssertionError, "POL-006: Pagamento"),
    ]
    for nome, estragar, excecao, trecho in cenarios:
        s3 = S3Falso(montar_origem())
        estragar(s3.origem)
        try:
            executar(s3)
        except excecao as erro:
            assert trecho in str(erro), (nome, erro)
        else:
            raise RuntimeError(f"o handler aceitou: {nome}")
        assert not s3.gravados, (nome, list(s3.gravados))
        print(f"ok: {nome} -> falha sem gravar")

    del os.environ["BUCKET"]
    try:
        executar(S3Falso(montar_origem()))
    except KeyError:
        print("ok: sem BUCKET -> falha")
    else:
        raise AssertionError("o handler não falhou sem BUCKET")


def verificar_falha_na_gravacao() -> None:
    """Erro do S3 na segunda gravação é relançado, e o log mostra a chave que falhou."""

    class S3ComFalha(S3Falso):
        def put_object(self, Bucket: str, Key: str, Body: bytes) -> dict[str, Any]:
            if Key == VIGENTES:
                raise ConnectionError("S3 indisponível")
            return super().put_object(Bucket, Key, Body)

    s3 = S3ComFalha(montar_origem())
    try:
        executar(s3)
    except ConnectionError:
        assert list(s3.gravados) == [DOCUMENTOS], list(s3.gravados)
        assert captura.linhas[-1]["chave"] == VIGENTES, captura.linhas
        assert captura.linhas[-1]["situacao"] == "falhou", captura.linhas
        print("ok: falha na gravação -> erro relançado e chave no log")
    else:
        raise AssertionError("o handler engoliu a falha de gravação")


def verificar_leitura_do_assistente(s3: S3Falso) -> None:
    """O assistente lê o que a transformação grava, e a partição revogada nem existe para ele."""
    sem_revogados = {c: b for c, b in s3.gravados.items() if c != REVOGADOS}
    obtido = ler_chunks(S3Falso(sem_revogados), "simulado")
    local = gerar_chunks(carregar_documentos())
    esperado = local.loc[local["status"] == "vigente", obtido.columns].reset_index(drop=True)
    assert len(obtido) == 43 and obtido.to_dict("list") == esperado.to_dict("list"), obtido
    print("ok: assistente lê os Parquet reais sem a partição revogada -> mesmos 43 chunks do local")


if __name__ == "__main__":
    os.environ["BUCKET"] = "simulado"
    simulado = verificar_insumos_reais()
    verificar_schemas(simulado)
    verificar_chunks(simulado)
    verificar_reexecucao(simulado)
    verificar_leitura_do_assistente(simulado)
    verificar_sem_revogados()
    verificar_falha_na_gravacao()
    verificar_falhas()

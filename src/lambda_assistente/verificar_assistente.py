"""Verifica o assistente com os Insumos reais e S3 e Bedrock simulados, sem AWS.

Uso, na raiz do projeto:
uv run python -B src/lambda_assistente/verificar_assistente.py
"""

import contextlib
import io
import json
import logging
import os
import sys
import types
from collections.abc import Callable
from pathlib import Path
from typing import Any

RAIZ = Path(__file__).resolve().parents[2]
# No fim do caminho: com o pacote em PYTHONPATH, é o código dele que é importado.
sys.path.append(str(RAIZ))

boto3_falso = types.ModuleType("boto3")
sys.modules["boto3"] = boto3_falso

from src.lambda_assistente import handler  # noqa: E402  (antes de abrir o src/ da raiz)

import src  # noqa: E402

# Só depois do handler: um módulo que falte no pacote já teria falhado acima.
src.__path__.append(str(RAIZ / "src"))

import fastparquet  # noqa: E402
import pandas as pd  # noqa: E402

import comparar  # noqa: E402
from src import carregamento  # noqa: E402
from src.chunking import gerar_chunks  # noqa: E402
from src.config import INSTRUCAO_MODELO, MSG_NAO_ENCONTRADO  # noqa: E402
from src.indexacao import construir_indice  # noqa: E402
from src.resposta import formatar_saida, responder  # noqa: E402

DOCUMENTOS = "trusted/documentos/documentos.parquet"
VIGENTES = "trusted/chunks/status=vigente/chunks.parquet"
DENTISTA = "O plano de saúde cobre dentista?"
MODELO = "modelo-simulado"
GUARDRAIL = "guardrail-simulado"
GUARDRAIL_VERSAO = "1"


class Memoria(io.BytesIO):
    """BytesIO que continua legível depois que o fastparquet o fecha."""

    def close(self) -> None:
        pass


def para_parquet(df: pd.DataFrame) -> bytes:
    saida = Memoria()
    fastparquet.write("memoria", df, write_index=False, open_with=lambda *_: saida)
    return saida.getvalue()


# config.py calcula os caminhos a partir de onde está, e no pacote não há Insumos.
carregamento.CORPUS_DIR = RAIZ / "Insumos/corpus"
carregamento.METADADOS_CSV = RAIZ / "Insumos/metadados.csv"
df_docs = carregamento.carregar_documentos()
df_local = gerar_chunks(df_docs)
indice_local = construir_indice(df_local)
df_vigentes = df_local[df_local["status"] == "vigente"].reset_index(drop=True)
indice_vigentes = construir_indice(df_vigentes)
gabarito = pd.read_csv(RAIZ / "Insumos/perguntas_gabarito.csv")

documentos = df_docs.drop(columns=["texto", "n_palavras"])
COLUNAS_CHUNKS = ["doc_id", "secao", "texto"]
particao_vigente = df_vigentes[COLUNAS_CHUNKS]


def montar_objetos(
    docs: pd.DataFrame = documentos,
    vigentes: pd.DataFrame = particao_vigente,
) -> dict[str, bytes]:
    return {
        DOCUMENTOS: para_parquet(docs),
        VIGENTES: para_parquet(vigentes),
    }


OBJETOS = montar_objetos()


class S3Falso:
    def __init__(self, objetos: dict[str, bytes]) -> None:
        self.objetos = objetos
        self.lidas: list[str] = []

    def get_object(self, Bucket: str, Key: str) -> dict[str, Any]:
        self.lidas.append(Key)
        assert Key in (DOCUMENTOS, VIGENTES), f"leitura fora da política: {Key}"
        return {"Body": io.BytesIO(self.objetos[Key])}


class BedrockFalso:
    """Confere o pedido e responde com o texto que `responda(pergunta, trecho)` devolver."""

    def __init__(
        self,
        responda: Callable[[str, str], str],
        motivo: str = "end_turn",
        tokens: tuple[int, int] = (300, 60),
    ) -> None:
        self.responda = responda
        self.motivo = motivo
        self.tokens = tokens
        self.chamadas: list[tuple[str, str]] = []

    def converse(
        self,
        modelId: str,
        system: list[dict[str, str]],
        messages: list[dict[str, Any]],
        inferenceConfig: dict[str, Any],
        guardrailConfig: dict[str, str],
    ) -> dict[str, Any]:
        assert modelId == MODELO, modelId
        assert system == [{"text": INSTRUCAO_MODELO}], system
        assert inferenceConfig == {"maxTokens": 300, "temperature": 0}, inferenceConfig
        assert len(messages) == 1 and messages[0]["role"] == "user", messages
        assert guardrailConfig == {
            "guardrailIdentifier": GUARDRAIL,
            "guardrailVersion": GUARDRAIL_VERSAO,
        }, guardrailConfig
        primeiro, segundo = messages[0]["content"]
        texto, pergunta = primeiro["text"], segundo["guardContent"]["text"]["text"]
        assert set(primeiro) == {"text"} and set(segundo) == {"guardContent"}, messages
        assert texto.startswith("Trecho:\n") and texto.endswith("\n\nPergunta:\n"), texto
        trecho = texto.removeprefix("Trecho:\n").removesuffix("\n\nPergunta:\n")
        assert trecho in set(df_vigentes["texto"]), trecho
        self.chamadas.append((pergunta, trecho))
        return {
            "stopReason": self.motivo,
            "output": {"message": {"content": [{"text": self.responda(pergunta, trecho)}]}},
            "usage": {"inputTokens": self.tokens[0], "outputTokens": self.tokens[1]},
            "metrics": {"latencyMs": 500},
        }


class Captura(logging.Handler):
    def __init__(self) -> None:
        super().__init__()
        self.linhas: list[str] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.linhas.append(record.getMessage())


captura = Captura()
handler.logger.addHandler(captura)
criados: list[str] = []


def simular(s3: S3Falso, bedrock: BedrockFalso) -> None:
    def client(servico: str) -> Any:
        criados.append(servico)
        return {"s3": s3, "bedrock-runtime": bedrock}[servico]

    criados.clear()
    boto3_falso.client = client


def invocar(
    pergunta: str,
    versao: str,
    bedrock: BedrockFalso | None = None,
    s3: S3Falso | None = None,
) -> dict[str, Any]:
    simular(s3 or S3Falso(OBJETOS), bedrock or BedrockFalso(lambda p, t: "Resposta simulada."))
    return handler.handler({"pergunta": pergunta, "versao": versao}, None)


def campos(saida: str) -> dict[str, str]:
    linhas = saida.split("\n")
    return {
        "fonte": next(linha for linha in linhas if linha.startswith("FONTE: ")).removeprefix("FONTE: "),
        "score": next(linha for linha in linhas if linha.startswith("SCORE: ")).removeprefix("SCORE: "),
        "status": linhas[-1].removeprefix("STATUS: "),
    }


def esperar(excecao: type[BaseException], acao: Callable[[], Any], nome: str) -> BaseException:
    try:
        acao()
    except excecao as erro:
        return erro
    raise RuntimeError(f"aceitou: {nome}")


def verificar_gabarito() -> None:
    for pergunta, esperado, pergunta_id in zip(
        gabarito["pergunta"], gabarito["doc_esperado"], gabarito["pergunta_id"]
    ):
        extrativa = invocar(pergunta, "extrativa")["saida"]
        assert "bedrock-runtime" not in criados, pergunta_id
        esperada = formatar_saida(responder(pergunta, df_vigentes, *indice_vigentes))
        assert extrativa == esperada, pergunta_id
        com_revogados = campos(formatar_saida(responder(pergunta, df_local, *indice_local)))
        gerada = invocar(pergunta, "gerada")["saida"]
        a, b = campos(extrativa), campos(gerada)
        assert (a["fonte"], a["status"]) == (com_revogados["fonte"], com_revogados["status"]), a
        assert a["score"] == b["score"] and a["fonte"] == b["fonte"], (pergunta_id, a, b)
        if esperado == "nao_encontrado":
            assert a["status"] == b["status"] == "nao_encontrado", (pergunta_id, a, b)
            assert a["fonte"] == "nenhuma", a
            assert "bedrock-runtime" not in criados, pergunta_id
        else:
            assert a["status"] == b["status"] == "encontrado", (pergunta_id, a, b)
            assert a["fonte"].startswith(f"{esperado} | "), (pergunta_id, a)
            assert "RESPOSTA: Resposta simulada.\n" in gerada, gerada
    print("ok: P01 a P09 -> encontrado, FONTE esperada, FONTE e SCORE iguais nas duas versões")
    print("ok: FONTE e STATUS iguais aos do índice com revogados; só documentos e vigentes lidos")
    print("ok: P10 -> nao_encontrado nas duas, sem criar o cliente do Bedrock")


def verificar_marcador() -> None:
    score = campos(invocar(DENTISTA, "extrativa")["saida"])["score"]
    for texto in ("SEM_RESPOSTA", "O trecho não responde. SEM_RESPOSTA."):
        retorno = invocar(DENTISTA, "gerada", BedrockFalso(lambda p, t: texto))
        assert f"RESPOSTA: {MSG_NAO_ENCONTRADO}\n" in retorno["saida"], retorno
        obtido = campos(retorno["saida"])
        assert obtido == {"fonte": "nenhuma", "score": score, "status": "nao_encontrado"}, obtido
        assert retorno["medidas"]["tokens_entrada"] == 300, retorno
        assert retorno["medidas"]["tokens_saida"] == 60, retorno
    print("ok: marcador, só ou com texto em volta -> nao_encontrado, SCORE mantido, tokens contados")


def verificar_formato_e_falhas_do_modelo() -> None:
    saida = invocar(DENTISTA, "gerada", BedrockFalso(lambda p, t: "Uma linha.\r\n\nOutra."))["saida"]
    assert len(saida.splitlines()) == 5 and "RESPOSTA: Uma linha. Outra.\n" in saida, saida
    print("ok: resposta com quebra de linha -> saída com 5 linhas")

    for nome, bedrock in (
        ("resposta vazia", BedrockFalso(lambda p, t: " \n ")),
        ("stopReason max_tokens", BedrockFalso(lambda p, t: "Cortada", motivo="max_tokens")),
    ):
        esperar(AssertionError, lambda: invocar(DENTISTA, "gerada", bedrock), nome)
        print(f"ok: {nome} -> AssertionError")

    falha = ConnectionError("Bedrock indisponível")

    def falhar(pergunta: str, trecho: str) -> str:
        raise falha

    erro = esperar(
        ConnectionError, lambda: invocar(DENTISTA, "gerada", BedrockFalso(falhar)), "falha"
    )
    assert erro is falha
    print("ok: falha do Bedrock -> mesma exceção, sem resposta extrativa")


def verificar_entrada_invalida() -> None:
    for nome, pergunta, versao in (
        ("versão inválida", DENTISTA, "outra"),
        ("pergunta vazia", "  ", "gerada"),
        ("pergunta com quebra de linha", "Uma\nduas?", "gerada"),
    ):
        s3 = S3Falso(OBJETOS)
        esperar(AssertionError, lambda: invocar(pergunta, versao, s3=s3), nome)
        assert not s3.lidas and not criados, (nome, s3.lidas, criados)
        print(f"ok: {nome} -> AssertionError sem ler o S3")


def verificar_tabelas_discordantes() -> None:
    sem_pol_002 = particao_vigente[particao_vigente["doc_id"] != "POL-002"]
    revogados = df_local.loc[df_local["status"] == "revogada", COLUNAS_CHUNKS]
    com_revogados = pd.concat([particao_vigente, revogados])
    trocado = documentos.assign(
        status=documentos["status"].where(documentos["doc_id"] != "POL-002", "revogada")
    )
    for nome, objetos in (
        ("documento só em documentos", montar_objetos(vigentes=sem_pol_002)),
        ("documento só em chunks", montar_objetos(docs=documentos[documentos["doc_id"] != "POL-002"])),
        ("revogado em documentos, mas na partição vigente", montar_objetos(docs=trocado)),
        ("POL-004 na partição vigente", montar_objetos(vigentes=com_revogados)),
        ("doc_id repetido", montar_objetos(docs=pd.concat([documentos, documentos.head(1)]))),
    ):
        s3 = S3Falso(objetos)
        esperar(AssertionError, lambda: invocar(DENTISTA, "extrativa", s3=s3), nome)
        print(f"ok: {nome} -> AssertionError")


def verificar_medidas_e_log() -> None:
    chaves = {
        "tokens_entrada",
        "tokens_saida",
        "latencia_modelo_ms",
        "latencia_leitura_ms",
        "latencia_indice_ms",
        "latencia_total_ms",
        "primeira_execucao",
        "guardrail_interveio",
    }
    handler._primeira_execucao = True
    captura.linhas.clear()
    s3 = S3Falso(OBJETOS)
    primeira = invocar(DENTISTA, "extrativa", s3=s3)["medidas"]
    segunda = invocar(DENTISTA, "gerada")["medidas"]
    assert sorted(s3.lidas) == sorted([DOCUMENTOS, VIGENTES]), s3.lidas
    assert set(primeira) == set(segunda) == chaves, (primeira, segunda)
    assert primeira["primeira_execucao"] is True and segunda["primeira_execucao"] is False
    assert (primeira["tokens_entrada"], primeira["latencia_modelo_ms"]) == (0, None), primeira
    assert segunda["latencia_modelo_ms"] == 500, segunda
    assert len(captura.linhas) == 2, captura.linhas
    for linha, versao in zip(captura.linhas, ("extrativa", "gerada")):
        assert "\n" not in linha and "dentista" not in linha and "Resposta" not in linha, linha
        registro = json.loads(linha)
        assert set(registro) == chaves | {"versao", "status"}, registro
        assert registro["versao"] == versao, registro
    print("ok: medidas com as chaves previstas, primeira_execucao só na primeira, log sem a pergunta")


def verificar_guardrail() -> None:
    score = campos(invocar(DENTISTA, "extrativa")["saida"])["score"]
    mensagem = "Assunto fora das políticas internas."
    # Bloqueio na entrada (o modelo não é chamado) e na saída (os tokens já foram gastos).
    for tokens in ((0, 0), (300, 60)):
        bloqueio = BedrockFalso(lambda p, t: mensagem, "guardrail_intervened", tokens)
        captura.linhas.clear()
        retorno = invocar(DENTISTA, "gerada", bloqueio)
        saida, medidas = retorno["saida"], retorno["medidas"]
        assert len(saida.splitlines()) == 5 and mensagem not in saida, saida
        assert f"RESPOSTA: {MSG_NAO_ENCONTRADO}\n" in saida, saida
        assert campos(saida) == {"fonte": "nenhuma", "score": score, "status": "nao_encontrado"}, saida
        assert (medidas["tokens_entrada"], medidas["tokens_saida"]) == tokens, medidas
        assert medidas["guardrail_interveio"] is True, medidas
        assert len(captura.linhas) == 1 and "dentista" not in captura.linhas[0], captura.linhas
        assert json.loads(captura.linhas[0])["guardrail_interveio"] is True, captura.linhas
    recusa = invocar(DENTISTA, "gerada", BedrockFalso(lambda p, t: "SEM_RESPOSTA"))
    assert recusa["medidas"]["guardrail_interveio"] is False, recusa
    assert invocar(DENTISTA, "extrativa")["medidas"]["guardrail_interveio"] is False
    print("ok: guardrail na entrada e na saída -> nao_encontrado, tokens contados, medida no retorno e no log; recusa e extrativa dão False")


class LambdaFalsa:
    """Executa o handler no lugar da Lambda, com o modelo recusando a pergunta do dentista."""

    def __init__(self) -> None:
        self.invocacoes = 0
        self.s3 = S3Falso(OBJETOS)
        self.bedrock = BedrockFalso(
            lambda p, t: "SEM_RESPOSTA" if p == DENTISTA else "Resposta | simulada."
        )

    def invoke(self, FunctionName: str, Payload: bytes) -> dict[str, Any]:
        assert FunctionName == "horizonte-assistente", FunctionName
        self.invocacoes += 1
        simular(self.s3, self.bedrock)
        retorno = handler.handler(json.loads(Payload), None)
        return {"Payload": io.BytesIO(json.dumps(retorno).encode("utf-8"))}


def verificar_comparacao() -> None:
    lambda_falsa = LambdaFalsa()
    with contextlib.redirect_stdout(io.StringIO()) as impresso:
        passou = comparar.executar(lambda_falsa)
    texto = impresso.getvalue()
    linhas = texto.splitlines()
    assert passou and linhas[-1] == "conferências: ok", texto
    assert lambda_falsa.invocacoes == 23, lambda_falsa.invocacoes
    assert sum(linha.startswith("PERGUNTA: ") for linha in linhas) == 22, texto
    tabela = [linha for linha in linhas if linha.startswith("| ")]
    assert len(tabela) == 2 + 11, tabela
    assert all(linha.count("|") == 10 for linha in tabela), tabela

    lambda_falsa.bedrock = BedrockFalso(lambda p, t: "SEM_RESPOSTA")
    with contextlib.redirect_stdout(io.StringIO()) as impresso:
        passou = comparar.executar(lambda_falsa)
    recusadas = [linha for linha in impresso.getvalue().splitlines() if "(gerada): não trouxe" in linha]
    assert not passou and len(recusadas) == 9, recusadas

    class LambdaComErro:
        def invoke(self, FunctionName: str, Payload: bytes) -> dict[str, Any]:
            return {"FunctionError": "Unhandled", "Payload": io.BytesIO(b"erro simulado")}

    erro = esperar(AssertionError, lambda: comparar.executar(LambdaComErro()), "FunctionError")
    assert "erro simulado" in str(erro), erro
    print("ok: comparar -> 23 invocações, 22 saídas, 11 linhas; recusa indevida é divergência; FunctionError interrompe")


if __name__ == "__main__":
    os.environ["BUCKET"] = "simulado"
    os.environ["MODELO_ID"] = MODELO
    os.environ["GUARDRAIL_ID"] = GUARDRAIL
    os.environ["GUARDRAIL_VERSAO"] = GUARDRAIL_VERSAO
    verificar_gabarito()
    verificar_marcador()
    verificar_formato_e_falhas_do_modelo()
    verificar_entrada_invalida()
    verificar_tabelas_discordantes()
    verificar_medidas_e_log()
    verificar_guardrail()
    verificar_comparacao()

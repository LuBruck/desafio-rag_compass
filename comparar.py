"""Compara as versões extrativa e gerada na Lambda horizonte-assistente e imprime a tabela.

Uso, na raiz do projeto, com AWS_REGION definida: uv run comparar.py
Invoca a função e chama o modelo: tem custo.
"""

import csv
import json
import os
import re
import statistics
import sys
from pathlib import Path
from typing import Any

import boto3

from src.config import STATUS_ENCONTRADO, STATUS_NAO_ENCONTRADO

FUNCAO = "horizonte-assistente"
GABARITO = Path(__file__).resolve().parent / "Insumos/perguntas_gabarito.csv"
PERGUNTA_DENTISTA = "O plano de saúde cobre dentista?"
VERSOES = ("extrativa", "gerada")
PRECO_NOVA_LITE_ENTRADA_USD_POR_MILHAO = 0.06
PRECO_NOVA_LITE_SAIDA_USD_POR_MILHAO = 0.24
CAMPOS = re.compile(
    r"PERGUNTA: .*?\nRESPOSTA: (?P<resposta>.*?)\nFONTE: (?P<fonte>.*?)\n"
    r"SCORE: (?P<score>.*?)\nSTATUS: (?P<status>.*)",
    re.DOTALL,
)


def _invocar(cliente_lambda: Any, pergunta: str, versao: str) -> dict[str, Any]:
    retorno = cliente_lambda.invoke(
        FunctionName=FUNCAO,
        Payload=json.dumps({"pergunta": pergunta, "versao": versao}).encode("utf-8"),
    )
    conteudo = retorno["Payload"].read().decode("utf-8")
    assert "FunctionError" not in retorno, f"{pergunta} ({versao}): {conteudo}"
    return json.loads(conteudo)


def _linha_da_tabela(celulas: list[str]) -> str:
    return "| " + " | ".join(" ".join(c.split()).replace("|", "/") for c in celulas) + " |"


def _mediana(valores: list[int | None]) -> str:
    medidos = [valor for valor in valores if valor is not None]
    return f"{statistics.median(medidos):g}" if medidos else "-"


def conferir(
    resultados: list[tuple[dict[str, str], dict[str, Any], dict[str, Any]]],
) -> list[str]:
    """Compara cada (pergunta, extrativa, gerada) com o gabarito e devolve as divergências."""
    divergencias = []
    for item, extrativa, gerada in resultados:
        nome, esperado = item["pergunta_id"], item["doc_esperado"]
        if extrativa["score"] != gerada["score"]:
            divergencias.append(f"{nome}: SCORE diferente entre as versões")
        ambas_encontradas = extrativa["status"] == gerada["status"] == STATUS_ENCONTRADO
        if ambas_encontradas and extrativa["fonte"] != gerada["fonte"]:
            divergencias.append(f"{nome}: FONTE diferente entre as versões")
        for versao, obtido in zip(VERSOES, (extrativa, gerada)):
            if esperado == STATUS_NAO_ENCONTRADO:
                tokens = obtido["tokens_entrada"] + obtido["tokens_saida"]
                if obtido["status"] != STATUS_NAO_ENCONTRADO or tokens:
                    divergencias.append(
                        f"{nome} ({versao}): deveria ser nao_encontrado sem chamar o modelo"
                    )
            elif esperado and not (
                obtido["status"] == STATUS_ENCONTRADO
                and obtido["fonte"].startswith(f"{esperado} | ")
            ):
                divergencias.append(f"{nome} ({versao}): não trouxe {esperado}")
    return divergencias


def executar(cliente_lambda: Any) -> bool:
    """Roda as 11 perguntas nas duas versões, imprime o relatório e diz se as conferências passaram."""
    with GABARITO.open(encoding="utf-8", newline="") as arquivo:
        perguntas = list(csv.DictReader(arquivo))
    perguntas.append(
        {
            "pergunta_id": "Dentista",
            "pergunta": PERGUNTA_DENTISTA,
            "doc_esperado": "",
            "resposta_esperada": "sem resposta no trecho",
        }
    )

    # A primeira execução paga a inicialização: fica fora da comparação.
    aquecimento = _invocar(cliente_lambda, perguntas[0]["pergunta"], "gerada")
    print(f"Aquecimento: {json.dumps(aquecimento['medidas'])}\n")

    resultados = []
    for item in perguntas:
        por_versao = {}
        for versao in VERSOES:
            retorno = _invocar(cliente_lambda, item["pergunta"], versao)
            print(f"{item['pergunta_id']} ({versao})\n{retorno['saida']}\n")
            encontrados = CAMPOS.fullmatch(retorno["saida"])
            assert encontrados, f"saída fora do formato: {retorno['saida']}"
            por_versao[versao] = encontrados.groupdict() | retorno["medidas"]
        resultados.append((item, por_versao["extrativa"], por_versao["gerada"]))

    cabecalho = [
        "Pergunta",
        "Status (extrativa / gerada)",
        "Resposta gerada",
        "Gabarito",
        "Tokens (entrada / saída)",
        "Custo do modelo (US$)",
        "Latência do modelo (ms)",
        "Latência total (ms, extrativa / gerada)",
        "Fidelidade",
    ]
    print(_linha_da_tabela(cabecalho))
    print(_linha_da_tabela(["---"] * len(cabecalho)))
    for item, extrativa, gerada in resultados:
        custo = (
            gerada["tokens_entrada"] * PRECO_NOVA_LITE_ENTRADA_USD_POR_MILHAO
            + gerada["tokens_saida"] * PRECO_NOVA_LITE_SAIDA_USD_POR_MILHAO
        ) / 1_000_000
        latencia_modelo = gerada["latencia_modelo_ms"]
        print(
            _linha_da_tabela(
                [
                    f"{item['pergunta_id']}: {item['pergunta']}",
                    f"{extrativa['status']} / {gerada['status']}",
                    gerada["resposta"],
                    item["resposta_esperada"],
                    f"{gerada['tokens_entrada']} / {gerada['tokens_saida']}",
                    f"{custo:.6f}",
                    "-" if latencia_modelo is None else str(latencia_modelo),
                    f"{extrativa['latencia_total_ms']} / {gerada['latencia_total_ms']}",
                    "",
                ]
            )
        )

    print("\nMedianas em ms, sem o aquecimento:")
    for posicao, versao in enumerate(VERSOES, start=1):
        medianas = ", ".join(
            f"{nome} {_mediana([r[posicao][f'latencia_{nome}_ms'] for r in resultados])}"
            for nome in ("leitura", "indice", "modelo", "total")
        )
        print(f"{versao}: {medianas}")

    divergencias = conferir(resultados)
    print()
    if divergencias:
        print("conferências com divergências:", *divergencias, sep="\n")
    else:
        print("conferências: ok")
    return not divergencias


def main() -> None:
    cliente_lambda = boto3.client("lambda", region_name=os.environ["AWS_REGION"])
    sys.exit(0 if executar(cliente_lambda) else 1)


if __name__ == "__main__":
    main()

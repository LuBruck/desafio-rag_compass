"""Regras puras de proteção, usadas pelos hooks do Claude e pelo pre-commit do Git."""

import re

ARQUIVO_BUSCA = "src/busca.py"
PASTAS_SEM_IDENTIFICADORES = ("src/", "infra/", "sql/")

PADROES_SEGREDO: dict[str, re.Pattern[str]] = {
    "chave de acesso AWS": re.compile(r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b"),
    "chave secreta AWS": re.compile(
        r"(?i)secret_?access_?key[\"']?\s*[:=]\s*[\"']?[A-Za-z0-9/+]{40}"
    ),
    "token de sessão AWS": re.compile(
        r"(?i)session_?token[\"']?\s*[:=]\s*[\"']?[A-Za-z0-9/+=]{100,}"
    ),
    "chave de API do Bedrock": re.compile(r"\bABSK[A-Za-z0-9+/=]{20,}"),
    "token do GitHub": re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_\w{40,})"),
    "chave privada": re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    "senha ou chave de API literal": re.compile(
        r"(?i)\b(?:senha|password|api_?key)[\"']?\s*[:=]\s*[\"'][^\"'\s${}<>]{8,}[\"']"
    ),
}
PADRAO_ID_CONTA = re.compile(r"(?<![\w.-])\d{12}(?![\w.-])")
IDS_CONTA_FICTICIOS = {"000000000000", "123456789012"}
NOME_BUCKET = r"[a-z0-9][a-z0-9.-]{2,62}"
PADRAO_BUCKET = re.compile(
    rf"s3://{NOME_BUCKET}"
    rf"|arn:aws:s3:::{NOME_BUCKET}"
    rf"|(?i:bucket\w*)[\"']?\s*[:=]\s*[\"']{NOME_BUCKET}[\"']"
)


def encontrar_violacoes(caminho: str, texto: str) -> list[str]:
    """Descreve segredos e identificadores proibidos, sem repetir o valor encontrado.

    `caminho` é relativo à raiz do projeto. O nome do bucket só é proibido em src/, infra/
    e sql/, porque o enunciado exige esse nome como evidência em saidas.md.
    """
    violacoes = []
    for numero, linha in enumerate(texto.splitlines(), start=1):
        tipos = [tipo for tipo, padrao in PADROES_SEGREDO.items() if padrao.search(linha)]
        if set(PADRAO_ID_CONTA.findall(linha)) - IDS_CONTA_FICTICIOS:
            tipos.append("ID de conta AWS (use <ID_DA_CONTA>)")
        if caminho.startswith(PASTAS_SEM_IDENTIFICADORES) and PADRAO_BUCKET.search(linha):
            tipos.append("nome de bucket (use variável de ambiente ou ${BUCKET})")
        violacoes += [f"{caminho}, linha {numero} do trecho: {tipo}" for tipo in tipos]
    return violacoes

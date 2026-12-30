"""Hook PreToolUse (Bash): pede confirmação para o que altera a AWS ou gera custo.

Usa lista de permissão: só operações reconhecidas como leitura passam sem perguntar.
Não enxerga chamadas boto3 feitas dentro de um script Python executado pelo comando.
"""

import json
import re
import sys

SEPARADORES = re.compile(r"&&|\|\||[;&|\n()`\"']")
PREFIXOS = re.compile(
    r"^\s*(?:(?:\w+=\S*|sudo|env|time|nohup|command|exec|if|then|do|else|while|!|uv run"
    r"|timeout\s+\S+|xargs(?:\s+(?:-\S+|\{\}))*)\s+)*"
)
CHAMADA_AWS = re.compile(r"(?:\S*/)?aws(?:\s+(.*))?$")
DEPLOY_IAC = re.compile(
    r"\b(?:cdk|sam|terraform)\s+(?:-[^\s=;&|]+(?:=\S+|\s+[^-\s;&|]\S*)?\s+)*"
    r"(?:deploy|destroy|apply|bootstrap|sync)\b"
)
OPCOES_COM_VALOR = {"--region", "--profile", "--output", "--query", "--endpoint-url", "--color"}
OPERACAO_LEITURA = re.compile(
    r"(?:describe|get|list|head|filter|simulate|validate|lookup)-|(?:ls|tail|wait|help|list)$"
)
SERVICOS_COBRADOS_NA_LEITURA = {"ce"}


def eh_leitura(argumentos: str) -> bool:
    """Indica se os argumentos de `aws` são uma operação de leitura sem custo conhecido."""
    posicionais = []
    itens = iter(argumentos.split())
    for item in itens:
        if item in ("--version", "help"):
            return True
        if item in OPCOES_COM_VALOR:
            next(itens, None)
        elif not item.startswith("-"):
            posicionais.append(item)
    if len(posicionais) < 2:
        return False
    servico, operacao = posicionais[:2]
    return servico not in SERVICOS_COBRADOS_NA_LEITURA and bool(OPERACAO_LEITURA.match(operacao))


def exige_confirmacao(comando: str) -> bool:
    """Indica se o comando shell pode alterar recursos da AWS ou gerar custo."""
    if "boto3" in comando or DEPLOY_IAC.search(comando):
        return True
    for trecho in SEPARADORES.split(comando.replace("\\\n", " ")):
        chamada = CHAMADA_AWS.match(PREFIXOS.sub("", trecho).strip())
        if chamada and not eh_leitura(chamada.group(1) or ""):
            return True
    return False


def main() -> None:
    comando = json.load(sys.stdin)["tool_input"].get("command", "")
    if exige_confirmacao(comando):
        print(json.dumps({
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "ask",
                "permissionDecisionReason": "Este comando pode alterar recursos da AWS ou gerar "
                "custo (limite: US$ 5/mês). Pela regra do projeto, quem roda é você.",
            }
        }))


if __name__ == "__main__":
    main()

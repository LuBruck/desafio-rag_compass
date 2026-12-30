"""Hook PreToolUse (Edit/Write): protege src/busca.py e barra segredos."""

import json
import os
import sys
from pathlib import Path

from regras_protecao import ARQUIVO_BUSCA, encontrar_violacoes


def motivo_bloqueio(caminho: str, texto: str) -> str | None:
    """Retorna o motivo para negar a escrita, ou None se ela for permitida."""
    if caminho == ARQUIVO_BUSCA:
        return "src/busca.py é protegido: o enunciado proíbe alterar buscar()."
    violacoes = encontrar_violacoes(caminho, texto)
    return "Conteúdo proibido no repositório:\n" + "\n".join(violacoes) if violacoes else None


def main() -> None:
    dados = json.load(sys.stdin)
    entrada = dados["tool_input"]
    raiz = Path(os.environ.get("CLAUDE_PROJECT_DIR") or dados["cwd"]).resolve()
    arquivo = Path(entrada.get("file_path") or entrada.get("notebook_path")).resolve()
    if not arquivo.is_relative_to(raiz):
        return
    texto = entrada.get("content") or entrada.get("new_string") or entrada.get("new_source") or ""
    motivo = motivo_bloqueio(arquivo.relative_to(raiz).as_posix(), texto)
    if motivo:
        print(json.dumps({
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "deny",
                "permissionDecisionReason": motivo,
            }
        }))


if __name__ == "__main__":
    main()

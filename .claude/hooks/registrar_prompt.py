"""Hook UserPromptSubmit: anexa cada prompt a docs/uso_ia.md como rascunho do "Como usei IA".

Não escreve nada no stdout (o stdout deste hook entraria no contexto do Claude) e nunca
falha: qualquer erro é engolido para não bloquear o prompt.
"""

import json
import os
import re
import sys
from datetime import datetime
from pathlib import Path

ARQUIVO_LOG = Path("docs") / "uso_ia.md"
FERRAMENTA = "Claude Code"
PADRAO_PARTE = re.compile(r"^\s*(?:\[P|/parte\s+)([0-5])\b")

CABECALHO = """# Registro de uso de IA (rascunho)

Gerado automaticamente. Preencha os campos vazios de cada entrada e depois
condense o resultado na seção "Como usei IA" do README.md.
Não versionar: o prompt bruto pode conter dados sensíveis.
"""

MODELO_ENTRADA = """
---

## {data} · {ferramenta} · {parte}

**Prompt:**

{prompt}

- Resultado:
- Como validei:
- Aceitei / Rejeitei (motivo):
"""


def identificar_parte(prompt: str) -> str:
    """Retorna a Parte do desafio pelo prefixo `[P2]` ou `/parte 2` do prompt, ou pela env PARTE_DESAFIO."""
    correspondencia = PADRAO_PARTE.match(prompt)
    if correspondencia:
        return f"Parte {correspondencia.group(1)}"
    parte_env = os.environ.get("PARTE_DESAFIO")
    return f"Parte {parte_env}" if parte_env else "Parte ?"


def formatar_entrada(prompt: str, agora: datetime) -> str:
    """Monta o bloco Markdown de uma entrada do log."""
    return MODELO_ENTRADA.format(
        data=agora.strftime("%Y-%m-%d %H:%M"),
        ferramenta=FERRAMENTA,
        parte=identificar_parte(prompt),
        prompt=prompt.strip(),
    )


def registrar(prompt: str, raiz_projeto: Path) -> None:
    """Anexa a entrada ao arquivo de log, criando-o com cabeçalho se não existir."""
    caminho = raiz_projeto / ARQUIVO_LOG
    caminho.parent.mkdir(parents=True, exist_ok=True)
    novo = not caminho.exists()
    with caminho.open("a", encoding="utf-8") as arquivo:
        if novo:
            arquivo.write(CABECALHO)
        arquivo.write(formatar_entrada(prompt, datetime.now()))


def main() -> None:
    try:
        dados = json.load(sys.stdin)
        prompt = dados.get("prompt", "")
        if not prompt.strip():
            return
        raiz = Path(os.environ.get("CLAUDE_PROJECT_DIR") or dados.get("cwd") or ".")
        registrar(prompt, raiz)
    except Exception:
        pass


if __name__ == "__main__":
    main()

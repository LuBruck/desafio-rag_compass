"""Hook Stop: avisa, sem bloquear, se há mudança de código sem mudança em saidas.md."""

import json
import os
import subprocess


def tem_mudanca(*caminhos: str) -> bool:
    """Indica se há mudança não commitada nos caminhos, incluindo arquivos novos."""
    saida = subprocess.run(
        ["git", "status", "--porcelain", "--", *caminhos],
        cwd=os.environ.get("CLAUDE_PROJECT_DIR"), capture_output=True, text=True, check=True,
    )
    return bool(saida.stdout.strip())


def main() -> None:
    if tem_mudanca("src", "infra", "sql") and not tem_mudanca("saidas.md"):
        print(json.dumps({
            "systemMessage": "Há mudanças em src/, infra/ ou sql/ sem evidência nova em saidas.md."
        }, ensure_ascii=False))


if __name__ == "__main__":
    main()

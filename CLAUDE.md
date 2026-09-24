# Desafio1 — Assistente RAG de políticas internas

Assistente que responde perguntas sobre 12 documentos de política interna (empresa fictícia Horizonte Tech), com resposta extrativa (texto do chunk, sem reescrita) e citação da fonte. Desafio individual do bootcamp AI/R Fellowship, entrega 29/09/2026.

## Comandos
- Setup: `uv sync` (alternativa: `pip install -r requirements.txt` em venv)
- Rodar: `uv run main.py`

## Pipeline (main.py)
Execução linear P0→P5: `carregar_documentos` → `gerar_chunks` → `construir_indice` → `avaliar` (que chama `buscar` e `responder` internamente).
Só `carregamento.py` (P0) está implementado; `chunking.py`, `indexacao.py`, `busca.py`, `resposta.py`, `avaliacao.py` são stubs (`NotImplementedError`).

## Armadilhas
- CSV usa `status == "revogada"` (feminino) — não `"revogado"`.
- Arquivos `.md`/`.csv` têm `\r\n` (Windows): sempre `.strip()` em seções e texto extraído.
- Filtro de vigência (excluir revogados) ocorre ANTES do ranqueamento, não depois.
- Resposta deve ser o texto do chunk intacto — reescrever conta como não cumprir o requisito.
- Bibliotecas permitidas: só pandas, scikit-learn, rank_bm25 e stdlib (sem NLTK/spaCy/unidecode).
- `THRESHOLD` em `config.py` está em `0.0` (placeholder) — decidir por varredura 0.00–0.60 na P4 (ver [[workflow]]).
- `Insumos/` fica na raiz do projeto e não entra no zip final de entrega.

@.claude/conventions/data-model.md
@.claude/conventions/workflow.md

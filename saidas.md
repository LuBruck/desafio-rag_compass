# Saídas — Assistente RAG de Políticas Internas

Gerado por `main.py`. Preencher conforme P0 a P5 forem implementadas.

## Parte 0 — Setup e leitura
|doc_id|status|n_palavras
| -----| ---- | ------ |
|POL-001|vigente|160
|POL-002|vigente|131
|POL-003|vigente|128
|POL-004|revogada|89
|POL-005|vigente|118
|POL-006|vigente|112
|POL-007|vigente|109
|POL-008|vigente|114
|POL-009|vigente|139
|POL-010|vigente|89
|POL-011|vigente|100
|FAQ-001|vigente|145
## Parte 1 — Chunking

Número total de chunks: 46

Chunks por documento:
|doc_id|n_chunks
| ---- | ------ |
|FAQ-001|6
|POL-002|4
|POL-003|4
|POL-006|4
|POL-007|4
|POL-008|4
|POL-009|4
|POL-011|4
|POL-001|3
|POL-004|3
|POL-005|3
|POL-010|3

Exemplo completo de chunk (todos os campos):
doc_id |titulo|secao|status|texto|n_palavras
| ---- | -----|---- | -----|---- | -------- |
|POL-001|Política de Onboarding|Objetivo|vigente|Esta política define as etapas dos primeiros 30 dias de um novo colaborador na Horizonte Tech.|16|

## Parte 2 — Indexação

## Parte 3 — Busca

## Parte 4 — Resposta e threshold

## Parte 5 — Avaliação

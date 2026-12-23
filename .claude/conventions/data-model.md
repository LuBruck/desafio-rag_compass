# Modelo de dados

## Corpus (`Insumos/corpus/*.md`)
- 12 arquivos: 11 `POL-*` + 1 `FAQ-001`.
- Estrutura: título `#`, cabeçalho `Empresa: ...` (preâmbulo, descartado — não vira chunk), seções marcadas com `##`.
- FAQ-001 repete conteúdo das políticas — pode "roubar" o top-1 de perguntas que esperam uma POL (documentar em `saidas.md` se ocorrer).
- Todos os títulos começam com "Política de..." — considerar como stopword candidata (ver ADR-009 em `docs/bootcamp/GUIA_DECISOES.md`).

## `metadados.csv`
Colunas: `doc_id, titulo, area_responsavel, vigencia_inicio, versao, status, arquivo`.
`status`: `"vigente"` (11) ou `"revogada"` (1) — feminino.

## `perguntas_gabarito.csv`
Colunas: `pergunta_id, pergunta, doc_esperado, secao_esperada, resposta_esperada`.
9 perguntas com resposta esperada + 1 negativa (`doc_esperado = nao_encontrado`), usada para validar o threshold.

## DataFrames intermediários esperados
- `df_docs` (P0): `doc_id, titulo, area_responsavel, vigencia_inicio, versao, status, arquivo, texto, n_palavras`.
- `df_chunks` (P1): `doc_id, titulo, secao, status, texto, n_palavras`.
- Retorno de `buscar()` (P3): `doc_id, titulo, secao, status, score, texto` (top-k).

## Tabelas na AWS (Fase 2, zona `trusted`, Parquet)
- `documentos`: as mesmas 7 colunas de `metadados.csv`.
- `chunks`: `doc_id, secao, texto, status`, particionada por `status`. Origem: 12 documentos e 46 seções (base da reconciliação raw × trusted).

# Workflow e convenções

## Convenções de código (ADR-004)
- Nomes de função/variável em português (`carregar_documentos`, `df_chunks`).
- Type hints completos e docstring curta em toda função pública.
- Validação por `assert` (fail-fast), não por exceptions customizadas nem logging.

## Decisões já tomadas (ver `docs/GUIA_DECISOES.md` para ADRs completas)
- Fit do TF-IDF usa todos os chunks (vigentes + revogados); o filtro de vigência é aplicado na busca, não no fit (ADR-011).
- `buscar(pergunta, k=3, incluir_revogados=False)` — testar também com `incluir_revogados=True` para provar que o filtro funciona.
- `responder()` retorna dict; `formatar_saida(dict)` formata os 5 campos de saída (PERGUNTA, RESPOSTA, FONTE, SCORE, STATUS).

## Decisões pendentes de experimento (não hardcode antes de rodar o experimento)
- ADR-008: qual texto indexar (`texto` puro vs `secao + texto` vs `titulo + secao + texto`).
- ADR-009: quais stopwords usar (lista fechada só depois do experimento de pré-processamento da P2; não incluir "nao").
- ADR-010: usar ngrams / `sublinear_tf` — só testar depois do básico funcionar.
- ADR-014: valor do `THRESHOLD` — varredura 0.00–0.60, viés conservador (mais perto do menor score positivo).

## Testes
Não há framework de testes (pytest/unittest). Validação é via `assert` em P0 e comparação com o gabarito na P5 (Hit@1, Hit@3).

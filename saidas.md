# Saídas — Assistente RAG de Políticas Internas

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

**Número total de chunks:** 46

**Chunks por documento:**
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

**Exemplo completo de chunk (todos os campos):**
doc_id |titulo|secao|status|texto|n_palavras
| ---- | -----|---- | -----|---- | -------- |
|POL-001|Política de Onboarding|Objetivo|vigente|Esta política define as etapas dos primeiros 30 dias de um novo colaborador na Horizonte Tech.|16|

## Parte 2 — Indexação
**Forma da matriz:** (46, 344)


**Pré-processamento:** lowercase + remoção de acentos (strip_accents='unicode') aplicados pelo TfidfVectorizer, para não distinguir 'política'/'Política' ou 'férias'/'ferias'.

Texto indexado = titulo + secao + texto concatenados (ADR-008, opção c): título e seção carregam palavras-chave do documento (nome da política, nome da seção) que ajudam a discriminar chunks parecidos entre si; usar só o texto puro do chunk perde esse contexto estrutural na hora do ranqueamento. Stopwords (ADR-009) = STOP_MINIMA (artigos/preposições/conjunções do português + pronomes/termos comuns em pergunta) + domínio ('politica','empresa'), testado no notebook.

## Parte 3 — Busca

**Para P01, P02 e P10, a lista dos 3 chunks retornados com doc_id, seção e score (duas casas decimais).**


=== P01: 'Com quantos dias de antecedência devo solicitar minhas férias?' (doc_esperado=POL-002) ===
  POL-002    | Como solicitar                           | score=0.54
  POL-002    | Venda de dias                            | score=0.36
  POL-002    | Direito a férias                         | score=0.32

=== P02: 'Quantos dias por semana posso trabalhar de forma remota?' (doc_esperado=POL-005) ===
  POL-005    | Regra de trabalho remoto                 | score=0.47
  FAQ-001    | Posso trabalhar remoto todos os dias?    | score=0.27
  POL-001    | Primeira semana                          | score=0.11

=== P10: 'Qual é a política de estacionamento da empresa?' (doc_esperado=nao_encontrado) ===
  POL-001    | Objetivo                                 | score=0.00
  POL-001    | Primeira semana                          | score=0.00
  POL-001    | Primeiro mês                             | score=0.00
## Parte 4 — Resposta e threshold

**THRESHOLD** = 0.33

**Justificativa:** a varredura 0.00–0.60 mostra faixa válida de 0.01 a 0.33 (as 9 perguntas positivas respondidas e a P10 barrada em toda essa faixa); escolhido o maior valor da faixa, colado no menor score positivo (P05 = 0.3309), por viés conservador — em RH, responder errado com confiança é pior que encaminhar para Pessoas e Cultura.

**Saída P02:**
PERGUNTA: Quantos dias por semana posso trabalhar de forma remota?
RESPOSTA: O colaborador pode trabalhar de forma remota em até 3 dias por semana. Os dias presenciais obrigatórios são terça-feira e quinta-feira.
FONTE: POL-005 | Política de Trabalho Híbrido (versão 2) | Seção: Regra de trabalho remoto
SCORE: 0.47
STATUS: encontrado

**Saída P10:**
PERGUNTA: Qual é a política de estacionamento da empresa?
RESPOSTA: Não encontrei essa informação nas políticas vigentes. Procure a área de Pessoas e Cultura.
FONTE: nenhuma
SCORE: 0.00
STATUS: nao_encontrado

## Parte 5 — Avaliação

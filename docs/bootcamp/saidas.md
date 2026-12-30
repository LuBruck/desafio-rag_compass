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

|pergunta_id|doc_esperado|doc_retornado_1|score|status|acerto
| ---- | ---- | ---- | ---- | ---- | ---- |
|P01|POL-002|POL-002|0.54|encontrado|sim
|P02|POL-005|POL-005|0.47|encontrado|sim
|P03|POL-003|POL-003|0.67|encontrado|sim
|P04|POL-006|POL-006|0.53|encontrado|sim
|P05|POL-009|POL-009|0.33|encontrado|sim
|P06|POL-007|POL-007|0.65|encontrado|sim
|P07|POL-008|POL-008|0.43|encontrado|sim
|P08|POL-009|POL-009|0.53|encontrado|sim
|P09|POL-010|POL-010|0.57|encontrado|sim
|P10|nao_encontrado|nenhuma|0.00|nao_encontrado|sim

**Hit@1** = 1.00 (9/9)
**Hit@3** = 1.00 (9/9)
**Hit@1 por seção** = 1.00 (9/9)

**Análise de erro:** nenhuma das 9 perguntas com resposta errou, mas a P05 (score 0.33) fica exatamente no THRESHOLD — margem zero. Causa: os termos "tamanho" e "corporativa" da pergunta não aparecem no chunk de POL-009/Senhas ("no mínimo 12 caracteres"), diluindo a similaridade de cosseno. Correção testável: acrescentar verbos genéricos à STOPWORDS_PT eleva o score para 0.35 sem afetar Hit@1 nem a P10 (detalhes em ADR-009), mas o ganho (+0.016) não compensa reduzir ainda mais o vocabulário nem o risco de overfitting no gabarito de 10 perguntas — como o THRESHOLD é sempre o menor score positivo, sempre haverá alguma pergunta no limite.

## Stretch B — TF-IDF vs BM25

**Tokenização:** BM25Okapi (rank_bm25, k1=1.5, b=0.75) sobre titulo+secao+texto, tokenizado com `vetorizador.build_analyzer()` do TF-IDF (lowercase, strip_accents, STOPWORDS_PT) — mesmo pré-processamento, só o ranqueamento muda. Fit inclui revogados; filtro de vigência antes do ranqueamento.

**THRESHOLD_BM25** = 6.29

**Justificativa:** Varredura de 0,00 ao score máximo das positivas (passo 0,01) sobre scores brutos do BM25: faixa válida 0,01 a 6,29 (as 9 perguntas positivas respondidas e a P10 barrada em toda essa faixa). Threshold escolhido pelo maior valor válido da faixa, colado ao menor score positivo (P05 = 6,2983): THRESHOLD_BM25 = 6,29 — viés conservador, mesmo critério da ADR-014. Mesma ressalva: só 1 negativa no gabarito, margem frágil fora da amostra

**TF-IDF (THRESHOLD = 0.33):**
|pergunta_id|doc_esperado|doc_retornado_1|score|status|acerto
| ---- | ---- | ---- | ---- | ---- | ---- |
|P01|POL-002|POL-002|0.54|encontrado|sim
|P02|POL-005|POL-005|0.47|encontrado|sim
|P03|POL-003|POL-003|0.67|encontrado|sim
|P04|POL-006|POL-006|0.53|encontrado|sim
|P05|POL-009|POL-009|0.33|encontrado|sim
|P06|POL-007|POL-007|0.65|encontrado|sim
|P07|POL-008|POL-008|0.43|encontrado|sim
|P08|POL-009|POL-009|0.53|encontrado|sim
|P09|POL-010|POL-010|0.57|encontrado|sim
|P10|nao_encontrado|nenhuma|0.00|nao_encontrado|sim

**BM25 (THRESHOLD_BM25 = 6.29):**
|pergunta_id|doc_esperado|doc_retornado_1|score|status|acerto
| ---- | ---- | ---- | ---- | ---- | ---- |
|P01|POL-002|POL-002|9.67|encontrado|sim
|P02|POL-005|POL-005|9.72|encontrado|sim
|P03|POL-003|POL-003|12.58|encontrado|sim
|P04|POL-006|POL-006|10.95|encontrado|sim
|P05|POL-009|POL-009|6.30|encontrado|sim
|P06|POL-007|POL-007|10.58|encontrado|sim
|P07|POL-008|POL-008|9.64|encontrado|sim
|P08|POL-009|POL-009|12.20|encontrado|sim
|P09|POL-010|POL-010|11.35|encontrado|sim
|P10|nao_encontrado|nenhuma|0.00|nao_encontrado|sim

|método|Hit@1|Hit@3|Hit@1 por seção|menor score positivo|score P10
| ---- | ---- | ---- | ---- | ---- | ---- |
|TF-IDF|1.00 (9/9)|1.00 (9/9)|1.00 (9/9)|0.33 (P05)|0.00
|BM25|1.00 (9/9)|1.00 (9/9)|1.00 (9/9)|6.30 (P05)|0.00

**Conclusão:** TF-IDF e BM25 empataram no gabarito: Hit@1 = Hit@3 = Hit@1 por seção = 1,00 (9/9) para os dois, cada um com threshold próprio (0,33 e 6,29) separando perfeitamente as 9 positivas da negativa (P10 = 0,00 nos dois). As escalas não são comparáveis (cosseno normalizado vs. score bruto do BM25), mas em termos relativos os dois têm folga confortável. Com 12 documentos e 46 chunks curtos e parecidos, a normalização por tamanho e a saturação de frequência do BM25 têm pouco espaço para atuar — por isso o ranqueamento coincide caso a caso. 
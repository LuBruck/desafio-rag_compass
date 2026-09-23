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
Forma da matriz: (46, 344)


Pré-processamento: lowercase + remoção de acentos (strip_accents='unicode') aplicados pelo TfidfVectorizer, para não distinguir 'política'/'Política' ou 'férias'/'ferias'.

Texto indexado = titulo + secao + texto concatenados (ADR-008, opção c): título e seção carregam palavras-chave do documento (nome da política, nome da seção) que ajudam a discriminar chunks parecidos entre si; usar só o texto puro do chunk perde esse contexto estrutural na hora do ranqueamento.

Stopwords (ADR-009) = STOP_MINIMA (artigos/preposições/conjunções do português + pronomes/termos comuns em pergunta) + domínio ('politica','empresa'), testado no notebook contra STOP_MINIMA sozinha e STOP_AMPLA (~110 termos); 'politica' e 'empresa' aparecem em quase todo chunk do corpus e não discriminam documento nenhum, então foram promovidas de domínio para stopword. Congelada em STOPWORDS_PT (config.py).

Importante: esse pré-processamento vale só para a etapa de busca (TF-IDF). A resposta devolvida ao usuário usa df_chunks['texto'] original, sem lowercase, sem remoção de acento e sem concatenação — texto do chunk intacto, como exige o requisito de resposta extrativa.
## Parte 3 — Busca

## Parte 4 — Resposta e threshold

## Parte 5 — Avaliação

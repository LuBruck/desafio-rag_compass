# Guia de Produção — Assistente RAG de Políticas Internas

Documento de contexto para iniciar e conduzir o desafio (AI/R Fellowship SEP26 · Bootcamp · Sprint 2).
Entrega: **29/09/2026, 23h59**. Status das decisões: **Aceito** (fechada) ou **Proposto** (depende de experimento).

---

## 1. Resumo do sistema

Assistente que recebe uma pergunta em português, recupera por TF-IDF a seção de política mais parecida (só documentos vigentes), devolve o texto da seção **sem alteração** e cita a fonte. Se o maior score ficar abaixo do threshold, responde `nao_encontrado`.

```
metadados.csv + corpus/*.md
  → carregar_documentos()      df_docs            (P0)
  → gerar_chunks()             df_chunks          (P1)
  → construir_indice()         vetorizador, matriz (P2)
  → buscar(pergunta, k=3)      top-k vigentes     (P3)
  → responder(pergunta)        dict               (P4)
  → formatar_saida(dict)       5 campos em texto  (P4)
  → avaliar(gabarito)          tabela, Hit@1/@3   (P5)
```

Restrição central: nas Partes 0–5 só **pandas, scikit-learn, rank_bm25 e stdlib**. Sem NLTK, spaCy, unidecode ou tabulate.

---

## 2. Achados nos insumos (registrar no saidas.md)

| # | Achado | Impacto | Tratamento |
|---|---|---|---|
| A1 | `metadados.csv` usa `status = "revogada"`; o enunciado fala em "revogado". | Um `assert` com "revogado" falha. | Validar com o valor real (`vigente`: 11, `revogada`: 1). Registrar a divergência como observação. O filtro usa `== "vigente"`, então não é afetado. |
| A2 | CSVs com fim de linha `\r\n` (Windows). Os `.md` provavelmente também. | Nome de seção capturado por regex pode terminar com `\r` ("Senhas\r"). | `.strip()` no nome da seção e no corpo. |
| A3 | Existe **FAQ-001** (Perguntas Frequentes), vigente. | Pode repetir conteúdo das políticas e, se as seções forem escritas como perguntas, casar muito bem com as perguntas do gabarito. Risco de Hit@1 cair (retorna FAQ-001 em vez da POL esperada). | Hipótese a confirmar lendo o arquivo. Não excluir o FAQ (é vigente). Se acontecer, vira a análise de erro da P5. |
| A4 | Todo título começa com "Política de..." e as perguntas usam "política" e "empresa" (P10). | Se o título entrar no texto indexado, "politica" gera score para a P10 em qualquer chunk. | Ver ADR-008 e ADR-009 (stopwords de domínio). |
| A5 | Cabeçalho dos `.md` é a 2ª linha (`Empresa: ... | Status: vigente`), antes do primeiro `##`. | Não pode virar chunk. | Descartar tudo antes do primeiro `##` (título `#` + cabeçalho). |
| A6 | O gabarito tem `secao_esperada`. | Permite métrica mais rigorosa. | Hit@1 por seção como extra (ADR-015). |

Formato de um documento (exemplo real, POL-006):

```markdown
# POL-006 Política de Reembolso de Despesas
Empresa: Horizonte Tech Ltda. (empresa fictícia) | Área responsável: Financeiro | ...
## Despesas reembolsáveis
São reembolsáveis despesas de viagem a trabalho, ...
## Prazo para envio
A nota fiscal deve ser enviada no portal Financeiro em até 15 dias corridos ...
```

Colunas de `metadados.csv`: `doc_id, titulo, area_responsavel, vigencia_inicio, versao, status, arquivo`
Colunas de `perguntas_gabarito.csv`: `pergunta_id, pergunta, doc_esperado, secao_esperada, resposta_esperada`

### Riscos previstos por pergunta

| Pergunta | Risco | Por quê |
|---|---|---|
| P02 | POL-004 (revogada) e FAQ-001 | Mesmo tema em 3 documentos. É o teste da regra de vigência. |
| P05 | "senha" vs seção "Senhas" | Sem stemming, plural e singular são tokens diferentes (o corpo da seção deve ter "senha", o que ameniza). |
| P06 | Seção "Ciclo" | Nome de seção curto, quase sem palavra-chave. Depende do corpo conter "junho", "dezembro", "avaliação". |
| P07 | "notebook"/"devolver" vs "equipamentos"/"devolução" | Sem stemming, "devolver" ≠ "devolucao". Pode depender só de "desligamento" e "dias". |
| P08 | Pergunta longa | Muitos termos; mais chance de casar parcialmente com vários chunks. |
| P10 | "politica", "empresa" | "estacionamento" provavelmente não existe no vocabulário. O score da P10 vem só de palavras genéricas. |

---

## 3. Stack e estrutura

```
desafio-rag/
├── pyproject.toml          # uv
├── uv.lock
├── .python-version
├── requirements.txt        # exportado do uv, para a banca rodar com pip
├── README.md               # onde colocar os insumos e como rodar
├── main.py                 # executa P0→P5
├── src/
│   ├── __init__.py
│   ├── config.py           # DATA_DIR, K, THRESHOLD, STOPWORDS_PT, mensagens
│   ├── carregamento.py     # P0
│   ├── chunking.py         # P1
│   ├── indexacao.py        # P2
│   ├── busca.py            # P3 — buscar()
│   ├── resposta.py         # P4 — responder(), formatar_saida()
│   ├── avaliacao.py        # P5
│   └── stretch_bm25.py     # Stretch B
├── notebooks/
│   └── exploracao.ipynb    # importa de src/, não duplica lógica
├── insumos/                # NÃO vai no zip
│   ├── corpus/
│   ├── metadados.csv
│   └── perguntas_gabarito.csv
├── saidas.md               # montado à mão
└── reflexao.md
```

Comandos de ambiente:

```bash
uv init desafio-rag && cd desafio-rag
uv add pandas scikit-learn rank_bm25
uv add --dev ipykernel                         # só para o notebook
uv export --format requirements-txt --no-dev > requirements.txt
uv run main.py
```

Zip final: `Desafio_Bootcamp_SEP26_SeuNome.zip` com código, `pyproject.toml`, `uv.lock`, `requirements.txt`, `README.md`, `saidas.md` e `reflexao.md`. **Sem** `insumos/` e sem `.venv/`.

---

## 4. Registro de decisões (ADRs)

### ADR-001 — Estrutura do código · Aceito
- **Decisão:** módulos em `src/` + `main.py` para a entrega; `notebooks/exploracao.ipynb` importa de `src/` para experimentos.
- **Motivo:** a banca lê as evidências no `saidas.md`; `.py` garante execução do início ao fim e atende "funções separadas, sem repetição" (rubrica 1, nota 5). O notebook serve à exploração do threshold sem duplicar código.
- **Alternativas:** só notebook (risco de estado oculto); só `.py` (exploração lenta).

### ADR-002 — Ambiente com uv · Aceito
- **Decisão:** uv com `pyproject.toml` + `uv.lock`; `requires-python = ">=3.10"`. Exportar `requirements.txt` para quem avaliar sem uv.
- **Consequência:** o README documenta os dois caminhos: `uv run main.py` e `pip install -r requirements.txt && python main.py`.

### ADR-004 — Convenções · Aceito
- Nomes em português, coerentes com o enunciado (`buscar`, `responder`, `df_chunks`).
- Type hints e docstring curta em toda função.
- `assert` de validação nos pontos críticos (12 docs, contagem de status, nenhum chunk vazio, nenhum revogado no retorno de `buscar`).
- Git desde o primeiro commit.

### ADR-005 — Caminho dos insumos · Aceito
- **Decisão:** `DATA_DIR = Path("insumos")` em `config.py`, relativo à raiz do projeto.
- **Consequência:** o README diz exatamente onde a banca deve colocar a pasta.

### ADR-006 — Leitura e contagem (P0) · Aceito
- `read_text(encoding="utf-8")` explícito.
- Número de palavras: `len(re.findall(r"\w+", texto))` (ignora `#`, `-` e pontuação).
- Validação: 12 linhas; `status`: 11 `vigente` + 1 `revogada` (achado A1).
- Checar se todo `arquivo` do CSV existe na pasta e se todo `.md` da pasta está no CSV.

### ADR-007 — Chunking (P1) · Aceito
- Divisão por regex ancorada no início da linha: `re.split(r"^##\s+(.+?)\s*$", texto, flags=re.MULTILINE)`.
- Tudo antes do primeiro `##` (título `#` e linha `Empresa:`) é descartado.
- Se houver `###`, ele continua dentro do chunk da `##` correspondente.
- `.strip()` no nome da seção e no corpo (achado A2). O conteúdo interno não é alterado.
- `df_chunks` com exatamente: `doc_id, titulo, secao, status, texto`, mais `n_palavras` para a observação de tamanhos.
- Evidência: total, contagem por documento, um chunk completo, estatística de tamanho (mín/média/máx) com um comentário.

### ADR-008 — Texto usado na indexação · Proposto (decidir no experimento da P2)
- **Contexto:** `titulo` e `secao` já são colunas separadas em `df_chunks`, como o enunciado pede. O nome da seção tem termos que o usuário digita ("Prazo para envio", "Vale-refeição").
- **Decisão proposta:** **não** criar uma coluna nova no `df_chunks`. O texto indexado é montado dentro de `construir_indice()` a partir das colunas existentes. `df_chunks["texto"]` fica intacto e é o que vai na RESPOSTA.
  ```python
  def montar_texto_indexado(df, usar_titulo: bool, usar_secao: bool) -> pd.Series:
      partes = [df["texto"]]
      if usar_secao:
          partes.insert(0, df["secao"])
      if usar_titulo:
          partes.insert(0, df["titulo"])
      return pd.concat(partes, axis=1).agg(" ".join, axis=1)
  ```
- **Configurações a comparar:** (a) só `texto`; (b) `secao + texto`; (c) `titulo + secao + texto`.
- **Tendência:** (b) ou (c). Em (c), o título adiciona "reembolso", "despesas", "ferias", mas também "politica" em todos os chunks, o que aumenta o score da P10 (achado A4) se "politica" não for stopword.
- **Critério:** Hit@1 e margem entre o menor score positivo e o score da P10.

### ADR-009 — Pré-processamento (P2) · Proposto (decidir no experimento)
- `lowercase=True` (obrigatório) e `strip_accents="unicode"` (aceito).
- Stopwords em lista manual, normalizada com a mesma remoção de acentos do vetorizador (senão não casa e o scikit-learn emite warning).
- Três listas a comparar:
  - **mínima:** artigos, preposições e palavras de pergunta (`qual, quais, quanto, quantos, como, posso, pode, devo, meu, minha, ...`);
  - **mínima + domínio:** acrescenta `politica, empresa`;
  - **ampla:** ~150 palavras.
- **"nao" nunca entra na lista**: muda o sentido de uma política (P08).
- Evidência: frase de decisão com motivo + tamanho do vocabulário.
- **Decisão fechada:** lista mínima + domínio (`politica`, `empresa`), congelada em `config.py::STOPWORDS_PT`.

**Revisão pós-hoc (P5, na análise de erro da P05 — score 0.33, colado no THRESHOLD):** testadas 5 variantes da lista sobre o pipeline real (`buscar` + gabarito completo), medindo Hit@1, score da P05 e score/margem da P10:

| Variante | Hit@1 | score P05 | score P10 | margem (menor positivo − P10) |
|---|---|---|---|---|
| 1. atual (`STOPWORDS_PT`) | 9/9 | 0.3309 | 0.0000 | 0.3309 |
| 2. sem stopwords | 9/9 | 0.3395 | 0.2394 | 0.1001 |
| 3. atual sem `politica`/`empresa` | 9/9 | 0.3300 | 0.2514 | 0.0786 |
| 4. atual sem termos interrogativos (`qual`, `como`, `posso`, ...) | **8/9** | 0.3309 | 0.0000 | 0.3309 |
| 5. atual + verbos genéricos (`deve`, `devem`, `ser`, `estar`, `ter`, `sao`) | 9/9 | **0.3471** | 0.0000 | **0.3471** |

- **Confirma a decisão fechada:** remover `politica`/`empresa` (variante 3) ou zerar stopwords (variante 2) quase triplica o score da P10, encolhendo a margem de segurança de 0.33 para ~0.08–0.10 — a lista de domínio está fazendo o trabalho que o ADR previu (achado A4). Remover os termos interrogativos (variante 4) quebra Hit@1 (uma pergunta passa a errar o documento).
- **Achado novo, não aplicado:** acrescentar verbos genéricos de baixo valor semântico à lista atual (variante 5) eleva o score da P05 (a pergunta de menor margem) de 0.3309 para 0.3471, sem alterar Hit@1 nem o score da P10. Reduz o risco de falso negativo por flutuação mínima de score, mantendo a filosofia conservadora do ADR-014.
- **Próximo passo, se adotado:** atualizar `STOPWORDS_PT`, re-rodar a varredura 0.00–0.60 (nova faixa válida observada: [0.01, 0.34]) e ajustar `THRESHOLD` de acordo.
- **Conclusão: não aplicado.** Ganho marginal (+0.016 no score) não justifica reduzir ainda mais o vocabulário nem o risco de overfitting nas 10 perguntas do gabarito; além disso, como o `THRESHOLD` é definido como o menor score positivo (ADR-014), sempre haverá alguma pergunta colada no limite — mudar as stopwords só troca qual pergunta ocupa esse lugar, não elimina o caso-limite.

### ADR-010 — Parâmetros extras do TF-IDF · Proposto
- Testar `ngram_range=(1, 2)` e `sublinear_tf=True` só depois do básico funcionar.
- Entram na configuração final apenas se melhorarem Hit@1 ou a margem da P10.

### ADR-011 — Escopo do fit · Aceito
- **Decisão:** `fit` em todos os chunks (inclusive da POL-004); filtro de vigência na busca, como o enunciado descreve.
- **Consequência conhecida:** a POL-004 divide vocabulário com a POL-005 e reduz o IDF de termos como "remoto". Documentar o efeito; não é defeito.
- **Fase 2:** continua valendo no assistente local. A Lambda lê e indexa só os vigentes: decisão D7 de `docs/partes/parte-4.md`.

### ADR-012 — Busca (P3) · Aceito
- `buscar(pergunta, k=3, incluir_revogados=False) -> pd.DataFrame` com `doc_id, titulo, secao, status, score, texto`.
- Filtro de vigência **antes** do ranqueamento (garante k resultados vigentes).
- Pergunta sem nenhum termo do vocabulário gera vetor nulo e score 0 em tudo (caminho natural para `nao_encontrado`).
- Evidência extra: P02 rodada com `incluir_revogados=True` para mostrar que a POL-004 apareceria sem a regra.

### ADR-013 — Resposta (P4) · Aceito
- `responder(pergunta) -> dict` com `pergunta, resposta, fonte, score, status`; `formatar_saida(dict) -> str` gera os 5 campos.
- RESPOSTA = `texto` do chunk top-1, sem alteração.
- FONTE: `"{doc_id} | {titulo} | Seção: {secao}"`, com `titulo` vindo do `metadados.csv`.
- Comparação com o threshold usando o score cheio; arredondamento para 2 casas só na impressão.
- Mensagem padrão e rótulos como constantes em `config.py`. Sem cor, emoji ou símbolo.

### ADR-014 — Threshold (P4) · Proposto (valor definido após a varredura)
- **Método:**
  1. Congelar a configuração de pré-processamento (ADR-008, ADR-009, ADR-010).
  2. Coletar o score top-1 das 10 perguntas.
  3. Varrer thresholds de 0.00 a 0.60, passo 0.01, contando positivos respondidos (meta: 9) e negativos barrados (meta: P10).
  4. Identificar a faixa válida e escolher dentro dela com **viés conservador** (mais perto do menor positivo), porque em RH uma resposta errada com confiança é pior que encaminhar para Pessoas e Cultura.
- **Negativos:** apenas a P10 (decisão do autor, sem conjunto de validação próprio).
- **Consequência:** o threshold é ajustado com um único exemplo negativo; declarar essa limitação na justificativa e na reflexão.
- **Se não houver faixa válida** (P10 com score maior que algum positivo): voltar ao ADR-009 (stopwords de domínio primeiro). Se ainda assim não separar, aceitar o erro e usá-lo como análise da P5.
- **Limite:** o threshold não corrige documento errado com score alto; isso é problema de recuperação.
- Evidência: valor + justificativa em 1–2 frases citando a faixa observada + saídas completas de P02 e P10.

### ADR-015 — Avaliação (P5) · Aceito
- Hit@1 e Hit@3 calculados com `buscar(k=3)` sobre as 9 perguntas com resposta, **independentes do threshold**.
- Definição de acerto (escrita no saidas.md):
  - pergunta com resposta: `doc_retornado_1 == doc_esperado` **e** `STATUS == encontrado`;
  - P10: `STATUS == nao_encontrado`.
- Extra: Hit@1 por seção (`secao_retornada_1 == secao_esperada`).
- Análise de erro: pergunta com erro ou, se não houver, a de menor margem (top-1 perto do threshold ou top-1 e top-2 próximos). Formato: causa plausível + correção testável.

### ADR-016 — Stretch · Proposto
- **Ordem:** Opção B (BM25) primeiro; Opção A (LLM local via Ollama) só se sobrar tempo.
- **Opção B:**
  - Tokenização com `vetorizador.build_analyzer()` para que o pré-processamento seja o mesmo do TF-IDF (compara só o algoritmo).
  - Scores do BM25 não ficam entre 0 e 1, então o threshold do TF-IDF não serve. Fazer varredura própria sobre os scores brutos.
  - Não normalizar dividindo pelo maior score da própria pergunta: o top-1 viraria sempre 1.0 e o threshold perderia o sentido.
  - Evidência: tabela no formato da P5 para os dois métodos, Hit@1/Hit@3 e conclusão em até 5 linhas.
- **Opção A:** dependências isoladas (`uv add --optional stretch ...` ou só `urllib` da stdlib para chamar a API local do Ollama). Prompt recebe apenas os chunks recuperados e exige manter a FONTE.

---

## 5. Checklist por parte

### P0 — Setup e leitura
- [x] Projeto uv criado, dependências adicionadas, Git iniciado
- [x] Insumos em `insumos/` (fora do versionamento do zip)
- [x] `carregar_documentos()` lê o CSV e os 12 `.md` em utf-8
- [x] Coluna `n_palavras`
- [x] Evidência: tabela `doc_id | status | n_palavras` + observação sobre "revogada"

### P1 — Chunking
- [x] `gerar_chunks()` com regex `^##` multiline
- [x] Preâmbulo (título + `Empresa:`) descartado
- [x] `.strip()` em seção e corpo; nenhum chunk vazio
- [x] Colunas `doc_id, titulo, secao, status, texto` (+ `n_palavras`)
- [x] Evidência: total, por documento, um chunk completo, estatísticas de tamanho com comentário

### P2 — Indexação
- [x] `construir_indice()` com texto indexado configurável (ADR-008)
- [x] Lista `STOPWORDS_PT` normalizada, sem "nao"
- [x] Experimento no notebook: configurações (a/b/c) × listas de stopwords → Hit@1, score da P10, margem
- [x] Configuração final congelada em `config.py`
- [ ] Evidência: forma da matriz, vocabulário, frase de pré-processamento com motivo

### P3 — Busca
- [ ] `buscar()` com filtro antes do ranqueamento e `incluir_revogados=False`
- [ ] Assert: nenhum `revogada` no retorno padrão
- [ ] Evidência: top-3 de P01, P02, P10 (doc_id, seção, score com 2 casas)
- [ ] Evidência extra: P02 com `incluir_revogados=True`

### P4 — Resposta e threshold
- [ ] `responder()` (dict) + `formatar_saida()` (5 campos exatos)
- [ ] Varredura de thresholds e identificação da faixa válida
- [ ] Threshold escolhido com viés conservador; justificativa com os números
- [ ] Evidência: threshold + justificativa + saídas de P02 e P10

### P5 — Avaliação
- [ ] Tabela: `pergunta_id | doc_esperado | doc_retornado_1 | score | STATUS | acerto`
- [ ] Hit@1 e Hit@3 sobre as 9 perguntas
- [ ] P10 verificada
- [ ] Extra: Hit@1 por seção
- [ ] Análise de erro (até 5 linhas): causa + correção testável

### Stretch B
- [x] BM25 com o mesmo analisador
- [x] Threshold próprio por varredura
- [x] Tabela comparativa, Hit@1/Hit@3 dos dois métodos, conclusão

### Entrega
- [ ] `uv run main.py` roda do zero sem intervenção
- [ ] `requirements.txt` exportado e testado com pip
- [ ] README com instruções
- [ ] `reflexao.md` entre 150 e 300 palavras, respondendo às 3 perguntas
- [ ] Zip nomeado corretamente, sem `insumos/` e sem `.venv/`

---

## 6. Cronograma ajustado

| Dia | Foco |
|---|---|
| 22/09 (ter) | Setup uv + Git, P0 |
| 23/09 (qua) | P1; ler FAQ-001 e anotar dúvidas |
| 24/09 (qui) | Tira-dúvidas 10:00–11:30; P2 + experimentos de pré-processamento |
| 25/09 (sex) | P3; iniciar a varredura do threshold |
| 26–27/09 | **P4 completa** (threshold é a parte difícil, não deixar para segunda) |
| 28/09 (seg) | P5, montagem do saidas.md; Stretch B se possível |
| 29/09 (ter) | Reflexão, revisão, teste do zip do zero, envio |

---

## 7. Pendências em aberto

1. Ler o `FAQ-001_perguntas_frequentes.md` e confirmar ou descartar o risco A3.
2. Fechar ADR-008, ADR-009 e ADR-010 com o experimento da P2.
3. Fechar ADR-014 com a varredura (valor do threshold).
4. Levar ao tira-dúvidas (24/09): a divergência "revogado" × "revogada" e se a FONTE deve usar o título exatamente como no `metadados.csv`.

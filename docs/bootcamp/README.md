# Assistente RAG de Políticas Internas

Desafio Bootcamp SEP26 (AI/R Fellowship). Recupera por TF-IDF a seção de política
mais parecida com a pergunta, dentre os documentos vigentes, e devolve o texto
da seção sem alteração, citando a fonte.

## Insumos

Coloque a pasta de insumos em `Insumos/` na raiz do projeto, com esta estrutura:

```
Insumos/
├── corpus/           # 12 arquivos .md
├── metadados.csv
└── perguntas_gabarito.csv
```

## Como rodar

Com [uv](https://docs.astral.sh/uv/):

```bash
uv sync
uv run main.py
```

Sem uv (com pip):

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python main.py
```

`main.py` executa as partes P0 a P5. O `saidas.md` é montado à mão com as evidências.

## Notebook de experimentos

`notebooks/exploracao.ipynb` importa as funções de `src/` e reúne os testes e
experimentos feitos ao longo do desafio (pré-processamento, escolha de
stopwords, varredura de `THRESHOLD`, comparação TF-IDF x BM25) que embasaram as
decisões registradas em `docs/bootcamp/GUIA_DECISOES.md`.

## Documentação

A pasta `docs/bootcamp/` reúne o enunciado do desafio e as decisões tomadas:

- `docs/bootcamp/GUIA_DECISOES.md` — ADRs completas com a justificativa de cada decisão
  de projeto (pré-processamento, threshold, texto indexado, etc.).
- `docs/bootcamp/DESAFIO.md` — enunciado do desafio em texto.
- `docs/bootcamp/[AIR] [01 Fellowship] Desafio Bootcamp SEP26.pdf` — enunciado original em PDF.

## Estrutura

```
main.py                # executa P0->P5
src/
├── config.py          # caminhos, parametros, mensagens
├── carregamento.py     # P0 - leitura do corpus
├── chunking.py         # P1 - divisao em chunks por secao
├── indexacao.py        # P2 - TF-IDF
├── busca.py            # P3 - buscar()
├── resposta.py         # P4 - responder() / formatar_saida()
├── avaliacao.py        # P5 - avaliar()
└── stretch_bm25.py      # Stretch B (BM25)
notebooks/
└── exploracao.ipynb    # experimentos e testes de pre-processamento (importa de src/)
docs/bootcamp/
├── GUIA_DECISOES.md    # ADRs completas das decisões do projeto
├── DESAFIO.md          # enunciado do desafio
└── [AIR] [01 Fellowship] Desafio Bootcamp SEP26.pdf
```

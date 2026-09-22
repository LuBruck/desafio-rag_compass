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

`main.py` executa as partes P0 a P5 e escreve `saidas.md` com as evidências.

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
├── relatorio.py         # tabelas markdown para saidas.md
└── stretch_bm25.py      # Stretch B (BM25)
notebooks/
└── exploracao.ipynb    # experimentos de pre-processamento (importa de src/)
```

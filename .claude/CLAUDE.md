# Desafio 1 (Fase 2) — Assistente RAG da Horizonte Tech na AWS

Leva o assistente RAG de políticas internas (empresa fictícia Horizonte Tech) do Bootcamp para a AWS: ingestão por evento (S3 → Lambda), data lake raw/trusted/refined, catálogo Glue + consultas Athena, qualidade/reconciliação e `responder()` gerando resposta via Amazon Bedrock. Entrega individual: link do Pull Request no AI/R Learning, prazo 31/12/2026 23h. Enunciado completo: `docs/DESAFIO.md`. Desafio anterior (Bootcamp) arquivado em `docs/bootcamp/`.

## Comandos
- Setup: `uv sync` (alternativa: `pip install -r requirements.txt` em venv)
- Rodar assistente local: `uv run main.py`

## Entregáveis (raiz)
`README.md` (decisões, custo estimado, seção "Como usei IA"), `saidas.md` (evidência em texto por Parte, na ordem), `reflexao.md`. Pastas: `infra/` (política IAM e configs), `src/` (Lambda em `src/lambda_ingestao/` e assistente), `sql/` (consultas Athena).

## Armadilhas
- CSV usa `status == "revogada"` (feminino) — não `"revogado"`. POL-004 é a revogada.
- Arquivos `.md`/`.csv` têm `\r\n` (Windows): sempre `.strip()` em seções e texto extraído.
- Filtro de vigência (excluir revogados) ocorre ANTES do ranqueamento, não depois.
- `buscar()` NÃO pode ser alterado; só `responder()` muda (passa a chamar o Bedrock). `THRESHOLD` (0.33) é mantido: abaixo dele não se chama o modelo e retorna `nao_encontrado`.
- `FONTE` e `SCORE` vêm de `buscar()`, nunca do texto gerado. P10 (sem resposta no corpus) deve continuar `nao_encontrado`.
- Saída em texto puro com exatamente 5 campos (PERGUNTA, RESPOSTA, FONTE, SCORE, STATUS); sem cor, emoji ou símbolo. Toda evidência é em texto, sem imagem.
- Nada de chave, senha, token, ID de conta ou path absoluto no repositório. Nome de bucket é proibido em `src/`, `infra/` e `sql/` (usar variáveis de ambiente ou placeholder); em `saidas.md` é permitido, porque a Parte 0 exige esse nome como evidência.
- Limite de gasto: US$ 5/mês na conta AWS indicada; crawler Glue é cobrado por execução (rodar só quando o schema mudar). Remover recursos ao final e registrar em `saidas.md`.
- Ingestão deve ser idempotente: reenviar o mesmo arquivo não duplica resultado.
- `Insumos/` fica na raiz e está no `.gitignore` (não é versionado).

@conventions/fluxo-partes.md
@conventions/data-model.md
@conventions/workflow.md

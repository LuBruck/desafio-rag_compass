# Workflow e convenções

## Convenções de código (ADR-004)
- Nomes de função/variável em português (`carregar_documentos`, `df_chunks`).
- Type hints completos e docstring curta em toda função pública.
- Validação por `assert` (fail-fast), não por exceptions customizadas nem logging (na Lambda, `logging`/CloudWatch é exigido pelo desafio e é a exceção).

## Decisões do Bootcamp que continuam valendo (ADRs em `docs/bootcamp/GUIA_DECISOES.md`)
- No assistente local, o fit do TF-IDF usa todos os chunks (vigentes + revogados), e o filtro de vigência é aplicado na busca, não no fit (ADR-011). Na Lambda, só os vigentes são lidos e indexados (D7 de `docs/partes/parte-4.md`), e o filtro da busca continua.
- `buscar(pergunta, k=3, incluir_revogados=False)` não muda nesta fase.
- `responder()` retorna dict; `formatar_saida(dict)` formata os 5 campos de saída (PERGUNTA, RESPOSTA, FONTE, SCORE, STATUS).
- Stopwords, texto indexado e `THRESHOLD = 0.33` já foram decididos por experimento no Bootcamp (ADR-008/009/014): não reabrir.

## Regras da fase AWS
- Menor privilégio: política IAM mínima, cada permissão justificada e com teste de acesso negado.
- Infra fora da lógica de negócio: boto3/Bedrock/S3 ficam em módulos de integração; `buscar()` e o ranqueamento não importam SDK.
- Lambda idempotente (mesmo arquivo duas vezes não duplica) e com log de metadados no CloudWatch.
- Resposta gerada deve ser fiel ao chunk recuperado; comparar com a versão extrativa por pergunta (fidelidade, custo, latência).
- Registrar em `saidas.md` a evidência de cada Parte e, no README, o uso de IA (uma sugestão aceita e uma rejeitada, com motivo).

## Testes
Não há framework de testes (pytest/unittest). Validação é via `assert`, comparação com o gabarito (Hit@1, Hit@3) e as verificações de qualidade/reconciliação da Parte 3.

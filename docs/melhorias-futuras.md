# Melhorias possíveis do sistema

Situação em 29/12/2026: **nenhuma melhoria deste documento está implementada.** São planos possíveis, para fazer somente se sobrar tempo depois das Partes 3, 4 e 5. O básico do desafio não depende de nenhum deles.

A exceção é a última seção, "Teste do fluxo completo, ao final": ela não é opcional e precisa ser feita antes da remoção dos recursos na Parte 5.

## O que vale hoje

- **Gatilho:** o S3 dispara a Lambda de ingestão direto.
- **Controle de reenvio:** um arquivo JSON por conteúdo recebido, em `controle/ingestao/`.
- **Transformação:** invocada por comando, depois da carga completa.
- **Dado com problema:** a transformação para antes de gravar, e a versão anterior das tabelas continua intacta.

## Melhorias, em ordem sugerida

| Ordem | Melhoria | O que melhora | O que custa |
|---|---|---|---|
| 1 | EventBridge no lugar do gatilho direto | Várias Lambdas podem reagir ao mesmo arquivo | Refazer o gatilho, os testes e a evidência da Parte 1 |
| 2 | Transformação automática | Dispensa o comando manual | Depende da melhoria 1 e exige enviar o CSV por último |
| 3 | Quarentena | Um documento com problema não trava os outros | Mais um estado para gravar e acompanhar |
| 4 | DynamoDB no controle da ingestão | Consulta e atualização fáceis dos registros | Mais um serviço e novas permissões |
| 5 | SQS com fila de falhas | Eventos que falham não se perdem | Filas, permissões e custo a estimar |

### 1. EventBridge
O supervisor aprovou, desde que o disparo continue sendo a chegada do arquivo em `raw/`. Cuidados:
- Ativar o envio de eventos no bucket e filtrar a regra por `raw/`.
- Remover o gatilho direto, para a Lambda não ser disparada duas vezes.
- Adaptar `registro.py`: os dados passam a vir em `detail.bucket.name`, `detail.object.key`, `detail.object.size`, `detail.object.etag` e `time`.
- Testar se a chave chega codificada. A documentação consultada não esclarece.
- Registrar a configuração do bucket e a regra em `saidas.md`, e o motivo da escolha no `README.md`.
- Se aparecer "acesso negado", voltar ao gatilho direto e avisar o time de L&E.

### 2. Transformação automática
Uma segunda regra do EventBridge dispara a transformação quando `raw/metadados.csv` chega. Se só um documento mudar, é preciso reenviar o CSV. Ainda não foi confirmada com o supervisor.

### 3. Quarentena
O documento com problema fica fora de `trusted/`, os demais são processados e o motivo vai para um relatório reescrito a cada execução. O original continua em `raw/`.
- Se o assistente ler de `raw/`, a quarentena não o protege.
- Um documento já publicado que passe a ter defeito sumiria das tabelas.

### 4. DynamoDB
Substituiria os arquivos JSON de `controle/ingestao/` por uma tabela com um item por conteúdo recebido. A gravação condicional manteria a proteção contra duplicação. A role trocaria `s3:PutObject` por `dynamodb:PutItem`, e o teste de acesso negado precisaria ser revisto.

### 5. SQS
O supervisor recomendou deixar de fora por enquanto: não há ganho para este volume.

## Alternativas à quarentena

| Alternativa | Como funciona | Quando usar |
|---|---|---|
| Bloquear a publicação (atual) | Qualquer erro para tudo, e a última versão boa continua valendo | Poucos documentos, que precisam estar completos |
| Publicar com aviso | Grava tudo e registra o problema | Problemas leves, como um título fora do padrão |
| Validar antes do envio | Um script confere os arquivos antes de irem para `raw/` | Quando uma só pessoa envia os arquivos. Não substitui a validação na nuvem |
| Quarentena | Isola o documento com problema e segue com os demais | Muitos documentos, em que um erro não pode travar o resto |

Para o básico, a escolha é bloquear a publicação. A Parte 3 demonstrou esse tratamento com um campo vazio no CSV (`docs/partes/parte-3.md`, D4 e D5).

## Teste do fluxo completo, ao final

Decidido em 29/12/2026: ao testar o fluxo inteiro, provocar também uma falha para cada verificação da Parte 3. Até aqui, só a de nulos foi vista falhando. Precisa ser feito antes da remoção dos recursos na Parte 5.

- [ ] **Contagem e reconciliação** (`sql/07`, `sql/11` e `sql/12`): enviar a `raw/` a POL-006 com uma seção a mais e consultar antes de rodar a transformação. `raw` fica com 47 seções e `trusted` com 46.
- [ ] **Duplicidade** (`sql/09`): a transformação agora recusa seção repetida. Mostrar o bloqueio na AWS. Para ver a consulta falhar, o dado repetido precisa ser gravado direto em `trusted/`.
- [ ] **Schema** (`sql/10`): mudar o tipo de `versao` só no catálogo, consultar e desfazer.
- [ ] **Restauração:** reenviar os originais, rodar a transformação e conferir as 47 linhas com `passou`.

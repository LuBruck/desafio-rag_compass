# Parte 2: catálogo e consultas

Situação: concluída em 28/12/2026.

## Objetivo e rubrica

Tornar os dados consultáveis: tabelas `documentos` e `chunks` em Parquet na zona `trusted`, registradas no Glue Data Catalog e consultadas no Athena.

Dimensão 3 da rubrica (Catálogo e consulta). O nível 3 exige tabelas no Glue e 3 consultas corretas no Athena. O nível 5 exige também o particionamento justificado por dados varridos medidos.

## Arquitetura

1. Depois da carga em `raw/`, a função `horizonte-transformacao` é invocada por comando.
2. A função lê `raw/metadados.csv` e os documentos de `raw/corpus/`, e confere se as duas listas de arquivos são iguais.
3. A função gera os chunks com `gerar_chunks()`, o mesmo código do assistente, e valida os dados antes de gravar.
4. A função grava três objetos, sempre com as mesmas chaves:
   - `trusted/documentos/documentos.parquet`
   - `trusted/chunks/status=vigente/chunks.parquet`
   - `trusted/chunks/status=revogada/chunks.parquet`
5. O Glue Data Catalog tem o banco `horizonte_tech`, as duas tabelas e as duas partições, declarados no Terraform.
6. O Athena consulta as tabelas em um workgroup próprio e grava os resultados em `athena-resultados/`, fora das três zonas.

Entradas: `metadados.csv` e 12 documentos. Saídas esperadas: 12 linhas em `documentos` e 46 em `chunks` (43 vigentes e 3 revogadas).

### Esquema

| Tabela | Colunas |
|---|---|
| `documentos` | `doc_id` string, `titulo` string, `area_responsavel` string, `vigencia_inicio` date, `versao` string, `status` string, `arquivo` string |
| `chunks` | `doc_id` string, `secao` string, `texto` string e a partição `status` string |

## Decisões e tradeoffs

### D1: segunda Lambda, separada da ingestão
- **Escolha:** uma função só para a transformação, com role própria.
- **Alternativas:** script local; CTAS no Athena; Glue job; ampliar a função de ingestão.
- **O que ganho:** o pipeline não depende do computador do usuário. A role da ingestão continua com uma única ação de S3, e o teste de acesso negado da Parte 0 continua válido.
- **O que perco:** mais uma função, uma role e um log group para criar, explicar e remover.
- **Quando eu mudaria:** se o volume passasse do que cabe na memória ou nos 15 minutos da Lambda, um Glue job compensaria.

### D2: invocação por comando, e não por evento
- **Escolha:** uma invocação depois da carga completa.
- **Alternativas:** um evento por arquivo; agendamento; fila que agrupa os eventos.
- **O que ganho:** uma única execução, com o corpus completo. Um evento por arquivo reconstruiria as tabelas 13 vezes, e as primeiras falhariam por falta de arquivos.
- **O que perco:** se um documento mudar em `raw/`, a zona `trusted` fica desatualizada até a próxima invocação.
- **Quando eu mudaria:** se os documentos mudassem com frequência, eu adotaria o disparo automático descrito abaixo.
- **Evolução discutida (28/12/2026), fora desta entrega:** o usuário propôs carga completa na primeira vez e, depois, processamento a cada chegada, com uma pasta de pendências (quarentena) para documentos sem metadados. O desenho a que chegamos é `raw/` → EventBridge → SQS → Lambda, que relê `raw/` e reescreve as tabelas. Cada peça resolve um problema diferente:

| Peça | Problema que resolve | O que custa | Quando adotar |
|---|---|---|---|
| EventBridge | Avisar mais de um destino sobre o mesmo arquivo. O S3 não aceita duas notificações do mesmo tipo de evento com prefixos sobrepostos, e a ingestão já observa `raw/` | Mais um serviço e a troca do gatilho da Parte 1, que aguarda aval | Primeiro passo da automação |
| SQS com fila de falhas (DLQ) | Agrupar chegadas próximas e não perder eventos quando a função falha | Duas filas, mais permissões, um pequeno atraso e consultas constantes à fila | Junto com o EventBridge ou logo depois |
| Quarentena | Um documento sem metadados não trava os outros, e a pendência fica visível | Um estado a mais para gravar, ler e limpar. O CSV pode ser processado logo antes da marcação, e o documento ficaria preso até o próximo CSV | Com muitos documentos. Antes disso, basta deixar o documento em `raw/`, avisar no log e reler tudo quando o CSV chegar |
| Iceberg | Atualizar só parte de tabelas grandes (D3) | Mais permissões e manutenção da tabela | Com milhares de documentos ou gravações simultâneas |

  A SQS não substitui a quarentena: ela repete a tentativa por tempo, e não quando o CSV chega. O disparo automático também exigiria limitar a função a uma execução por vez, para uma versão antiga não sobrescrever a nova. Sem o EventBridge, a função de ingestão poderia chamar a de transformação, com uma permissão a mais.

### D3: reconstrução completa, com chaves fixas
- **Escolha:** cada execução refaz as tabelas inteiras e sobrescreve os mesmos três objetos. O arquivo de cada status é sempre gravado, mesmo sem linhas.
- **Alternativas:** nomes únicos por execução; um Parquet por documento, regravando só o alterado; tabela Iceberg com `MERGE`; CTAS, que falha se o destino já tiver dados.
- **Por que não atualizar só a parte alterada:** o usuário levantou essa opção, que é a melhor para volumes grandes. O S3 não permite editar uma linha dentro de um Parquet. Com um arquivo por documento, uma política revogada exigiria apagar o arquivo da partição antiga; se a limpeza falhasse, ela continuaria aparecendo como vigente. A origem tem cerca de 11 KB, então reprocessar tudo custa pouco e evita esse erro.
- **O que ganho:** a execução é idempotente. A role não precisa apagar objetos, e um documento que muda de status não fica duplicado nas duas partições.
- **O que perco:** cada execução reprocessa o que não mudou, e as três gravações não são uma transação. Uma falha no meio, ou uma consulta durante a execução, pode misturar versões. O tratamento é rodar de novo.
- **Quando eu mudaria:** com milhares de documentos, mudanças frequentes ou gravações simultâneas, uma tabela Iceberg daria transações e atualização por linha.

### D4: catálogo declarado no Terraform, sem crawler
- **Escolha:** banco, tabelas e partições em código.
- **Alternativas:** crawler do Glue; DDL no Athena; registro feito pela própria Lambda.
- **O que ganho:** os documentos podem variar à vontade, porque a Lambda padroniza a saída antes do catálogo. O schema fica versionado, sem custo por execução e sem role extra, e serve de referência para a verificação de schema da Parte 3.
- **O que perco:** uma coluna nova exige mudar o código da Lambda e o Terraform. O schema fica descrito nos dois lugares.
- **Falha proposital:** um status fora de `vigente` e `revogada` interrompe a execução. Sem isso, a linha iria para uma partição não registrada e sumiria das consultas sem aviso.
- **Documento sem metadados:** também interrompe a execução, antes de qualquer gravação. A versão anterior das tabelas continua intacta, e o documento continua em `raw/`. Marcá-lo como `revogada` protegeria o assistente, mas gravaria uma informação falsa e distorceria a reconciliação da Parte 3. A conferência entre o CSV e a pasta vem do Bootcamp (`src/carregamento.py`).
- **Quando eu mudaria:** para catalogar arquivos de terceiros direto, sem uma etapa que os padronize, ou com muitas tabelas mudando com frequência.

### D5: `chunks` particionada por `status`
- **Escolha:** a coluna pedida no enunciado.
- **Por que combina com o uso:** o assistente só responde com documentos vigentes, então o filtro por `status` aparece em toda consulta de consumo.
- **Nota (30/12/2026):** o assistente não usa o Athena. A justificativa correta está em `saidas.md`, seção 2.4.
- **O que ganho:** o Athena ignora os arquivos do outro status.
- **O que perco:** arquivos menores e mais partições. Os revogados são só 3 de 46 chunks, cerca de 5% do texto. Por isso, filtrar `vigente` economiza pouco, e a diferença grande aparece ao filtrar `revogada`.
- **Limite da economia:** o Athena cobra no mínimo 10 MB por consulta. Neste volume, os bytes lidos caem, mas o valor cobrado é o mesmo.
- **Quando eu mudaria:** a proporção de revogados tende a crescer a cada nova versão de política, e o ganho cresce junto. Se o filtro mais comum passasse a ser outro, a partição deveria acompanhar.

### D6: `versao` como texto e `vigencia_inicio` como data
- **Escolha:** `string` e `date`.
- **Alternativas:** deixar o pandas inferir os tipos, o que transforma `versao` em número decimal.
- **O que ganho:** `3.10` não vira `3.1`, e a vigência pode ser comparada como data. Uma data inválida interrompe a execução.
- **O que perco:** ordenar por `versao` segue a ordem de texto, não a numérica.
- **Quando eu mudaria:** se fosse preciso comparar versões, eu separaria a parte maior e a menor em colunas numéricas.

### D7: layer AWSSDKPandas para pandas e pyarrow
- **Escolha:** o layer público mantido pela AWS, com a versão fixada no Terraform.
- **Alternativas:** empacotar as bibliotecas no zip; imagem de contêiner.
- **O que ganho:** o pacote da função tem só o código do projeto, sem etapa de build.
- **O que perco:** as versões de pandas e pyarrow são as do layer, e não as do `pyproject.toml`.
- **Quando eu mudaria:** se fosse preciso uma versão diferente da que o layer oferece.

## Regras desta Parte
- `gerar_chunks()` é reaproveitada de `src/chunking.py`, sem cópia no repositório. O pacote da função é montado pelo Terraform.
- A função não grava em `raw/` nem em `controle/`. O evento da Parte 1 não observa `trusted/`, então a gravação não dispara a ingestão.
- Todas as validações acontecem antes da primeira gravação.
- O marcador vazio `trusted/` não fica dentro de nenhuma pasta de tabela, então não interfere nas consultas.
- As consultas usam sempre o workgroup do projeto. Os dados varridos vêm da estatística da execução, não de estimativa.
- Cada consulta de `sql/` fica em um arquivo, sem nome de bucket.

## Recursos, permissões e custo

| Recurso | Para que serve | Permissão necessária | Custo esperado | Como remover |
|---|---|---|---|---|
| Função `horizonte-transformacao` | Gerar as duas tabelas | Usuário: criar e invocar a função | Dentro do nível gratuito | `terraform destroy` |
| Role `horizonte-transformacao-role` e política inline | Identidade da função | Usuário: criar a role e repassá-la ao Lambda | Sem custo | `terraform destroy` |
| Log group `/aws/lambda/horizonte-transformacao` | Guardar os logs por 14 dias | Usuário: criar o grupo | Dentro do nível gratuito | `terraform destroy` |
| Banco `horizonte_tech`, 2 tabelas e 2 partições | Catálogo | Usuário: criar no Glue | Dentro do primeiro milhão de objetos gratuito | `terraform destroy` |
| Workgroup `horizonte-tech` | Fixar o local dos resultados e o limite por consulta | Usuário: criar no Athena | Sem custo próprio | `terraform destroy` |
| Consultas no Athena | Evidência | Usuário: executar consultas, ler `trusted/` e gravar em `athena-resultados/` | US$ 5 por TB, mínimo de 10 MB: cerca de US$ 0,00005 por consulta | Não se aplica |

Permissões da role da função:

| Ação | Recurso | Por que é necessária |
|---|---|---|
| `s3:GetObject` | `raw/metadados.csv` e `raw/corpus/*` | Ler a origem |
| `s3:ListBucket` | O bucket, somente com o prefixo `raw/corpus/` | Conferir se os arquivos da pasta são os mesmos do CSV |
| `s3:PutObject` | `trusted/documentos/*` e `trusted/chunks/*` | Gravar as tabelas |
| `logs:CreateLogStream` e `logs:PutLogEvents` | Log group da função | Gravar os logs |

Permissões deixadas de fora: `s3:DeleteObject`, porque as chaves são fixas (D3); ações do Glue e do Athena, porque o catálogo é do Terraform e as consultas são feitas pelo usuário.

Fontes consultadas em 28/12/2026: páginas de preços do Athena e do Glue, documentação de CTAS do Athena, limites do Lambda, filtros de notificação do S3 e página de layers do AWS SDK for pandas. No mesmo dia, uma consulta à conta mostrou acesso de leitura ao Glue e ao Athena, sem nenhum banco criado, e ao layer. A criação dos recursos foi confirmada no `apply`, também em 28/12/2026.

## Mudanças em relação ao plano
- 28/12/2026, no desenho: a conta que publica o layer (D7) é informada por `TF_VAR_conta_do_layer_pandas`, no `.env`. O valor é público, mas a trava do projeto barra qualquer ID de conta no repositório.
- 28/12/2026, na execução: a regra do projeto é que o usuário rode os comandos na AWS. O usuário rodou o `plan` e autorizou a IA a rodar o `apply` e os demais blocos, com descrição, custo e modificações informados antes de cada um. A mudança vale para esta Parte.
- 28/12/2026, na medição da partição: os pares planejados, com filtro de `doc_id`, mostraram pouca ou nenhuma redução (893 para 817 bytes e 5.113 para 5.113). A previsão de queda grande no par da POL-004 estava errada: o Parquet já permite pular o arquivo sem o documento. Com aprovação do usuário, foi medida também a leitura do corpus inteiro, que é a prevista para o assistente: 5.854 bytes sem filtro, 5.037 com `vigente` e 817 com `revogada`. Os pares originais continuam em `saidas.md`.
- 28/12/2026, na execução: o login expirou antes da reexecução, e a comparação deu um falso "mesmas chaves" ao comparar duas listas vazias. A saída foi descartada, e o teste foi repetido com conferência do login e da quantidade de objetos.
- 28/12/2026, na revisão do código: a função passou a recusar `doc_id` ou `arquivo` repetido no CSV, o que poderia deixar uma política revogada também como vigente. Os erros agora informam o documento ou a chave que falhou. Os dados já gravados não tinham repetição.
- 29/12/2026, na Parte 4: a justificativa da partição dizia que o filtro por `status` aparece em toda consulta de consumo. O assistente ficou diferente: ele lê as duas partições direto do S3, porque o índice da busca usa todos os chunks, e `buscar()` exclui os revogados. A partição continua valendo para as consultas no Athena sobre regras em vigor, como `sql/03_regras_vigentes_trabalho_remoto.sql`.
- 29/12/2026, na correção da Parte 4: o assistente passou a ler só a partição `vigente`, direto do S3, e a role dele não tem acesso à `revogada` (D7 de `docs/partes/parte-4.md`). Substitui a entrada anterior. A transformação e a tabela `chunks` continuam com as duas partições.

## Uso de IA

Ferramenta: Claude Code. Foi usada para ler o enunciado, consultar preços e limites, comparar arquiteturas, escrever o código, o Terraform e as consultas, e rodar os blocos na AWS.

| Sugestão da IA | Decisão | Motivo do usuário |
|---|---|---|
| Segunda Lambda para gerar o Parquet (D1) | Aceita | A ideia é deixar tudo rodando na nuvem. Não faz sentido manter no computador algo fácil de automatizar na AWS |
| Reescrita completa, por comando (D2 e D3) | Aceita depois de discussão: o usuário propôs processar por chegada, com quarentena, e perguntou sobre Iceberg e SQS. A proposta ficou registrada como evolução | Com só 12 arquivos, uma tabela Iceberg seria complexidade demais para este projeto |
| Catálogo no Terraform, sem crawler (D4) | Aceita depois de discussão: o usuário questionou se o schema declarado limitaria documentos que não seguem a tabela | Custo menor, e o schema declarado serve de referência para validar os dados |

Como o resultado foi validado: 16 cenários com `assert` e S3 simulado (`src/lambda_transformacao/verificar_transformacao.py`); `terraform plan` conferido antes do `apply`; resultado das consultas comparado com o esperado, calculado dos insumos; reexecução real com comparação de chaves, tamanhos e etags.

## Critério de pronto
- [x] Evidência em `saidas.md` com saída real
- [x] Nível 5 da rubrica conferido
- [x] Decisões e mudanças registradas
- [x] Uso de IA anotado

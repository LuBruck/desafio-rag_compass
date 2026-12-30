# Parte 0: setup

Situação: concluída. Foi reaberta em 24/12/2026 para mudar o local do registro de controle (D2), com novo teste de acesso negado, e concluída no mesmo dia.

## Objetivo e rubrica

Preparar o ambiente na AWS com menor privilégio: acesso confirmado, bucket com as zonas `raw`, `trusted` e `refined`, política IAM mínima para a Lambda e teste de acesso negado.

Dimensão 1 da rubrica (Ambiente e segurança). O nível 5 exige bucket em zonas, política mínima documentada, justificativa de cada permissão e evidência do teste de acesso negado.

## Arquitetura

1. Um bucket em `us-east-1`, com três prefixos: `raw/`, `trusted/` e `refined/`.
2. Uma role assumida somente pelo serviço Lambda, com a política mínima de `infra/politica-lambda.json`.
3. Um log group criado antes da função, com retenção de 14 dias.
4. Uma função `horizonte-ingestao`. Na Parte 0, ela recebe um código que só testa as permissões. Na Parte 1, o código é substituído pelo de ingestão, sem trocar a função nem a role.

Fluxo do teste: o usuário invoca a função, a função tenta uma ação permitida e duas proibidas, e devolve o resultado de cada uma em JSON.

Fluxo previsto para a Parte 1: arquivo chega em `raw/`, o evento do S3 dispara a função, e ela grava uma linha no CloudWatch Logs e um JSON por versão de arquivo em `controle/ingestao/`, fora das três zonas.

## Decisões e tradeoffs

### D1: a Lambda de ingestão só registra metadados
- **Escolha:** usar os dados que já vêm no evento do S3 (nome, tamanho, data e hora, etag), sem ler o arquivo.
- **Alternativas:** ler o arquivo para validar o conteúdo; gerar o Parquet na própria Lambda.
- **O que ganho:** a role não precisa de `s3:GetObject`. A política fica com uma única ação de S3, em um único prefixo.
- **O que perco:** o conteúdo não é validado na chegada, e o Parquet fica para outro componente, na Parte 2.
- **Quando eu mudaria:** se um arquivo inválido precisasse ser barrado na entrada.

### D2: registro em log e também em JSON no S3
- **Escolha:** uma linha no CloudWatch Logs por execução e um JSON em `controle/ingestao/<nome do arquivo>/<etag>.json`, gravado com escrita condicional (`If-None-Match: *`). A escrita condicional será implementada na Parte 1.
- **Atualização (27/12/2026):** a D3 da Parte 1 trocou o nome do arquivo pelo caminho completo dentro de `raw/` nessa chave.
- **Alternativas:** somente log; sobrescrever um JSON por arquivo (escolha anterior); DynamoDB com escrita condicional.
- **O que ganho:** a idempotência pode ser demonstrada. No reenvio do mesmo conteúdo, o S3 responde 412, o log registra que o arquivo já foi processado e a contagem de registros não muda. A verificação e a gravação são uma única operação, então dois eventos simultâneos não duplicam o registro. A escrita condicional exige somente `s3:PutObject`, que a role já tinha.
- **O que perco:** a role precisa de `s3:PutObject`, que não seria necessária se houvesse somente log. Se um arquivo mudar e depois voltar ao conteúdo antigo, a volta aparece como já processada.
- **Local do registro:** `controle/`, fora das três zonas, por orientação recebida do programa. A `trusted` guarda dado validado, entra na reconciliação da Parte 3 e é lida pelo Glue e pelo Athena; o controle se misturaria com o dado. O evento da Parte 1 deve filtrar o prefixo `raw/`, para que `controle/` não dispare a função.
- **Por que não DynamoDB:** seria mais um serviço, com mais uma permissão, mais um item de custo e mais um recurso para remover, sem ganho para 13 arquivos. Em 24/12/2026, `aws dynamodb list-tables` respondeu sem erro de acesso, com lista vazia. A criação de tabela não foi testada, então não sabemos se ela está liberada.
- **Quando eu mudaria:** se o controle precisasse de consultas ou de atualização de estado por arquivo, o DynamoDB passaria a compensar.

### D3: teste de acesso negado na mesma função
- **Escolha:** publicar primeiro um código de teste na função definitiva e substituí-lo na Parte 1.
- **Alternativas:** criar outra Lambda só para o teste; assumir a role pela CLI; usar o simulador do IAM.
- **O que ganho:** a chamada é real, com a mesma role da ingestão, sem recurso extra e sem ampliar quem pode assumir a role. O código de ingestão nunca contém código de teste.
- **O que perco:** para repetir o teste depois da Parte 1, é preciso publicar o código de teste de novo e desligar o evento antes.
- **Quando eu mudaria:** se o teste precisasse rodar continuamente, por exemplo em CI.

### D4: infraestrutura como código com Terraform
- **Escolha:** todos os recursos permanentes ficam em `infra/*.tf`. As políticas continuam em JSON, lidas pelo Terraform, para serem fáceis de revisar. O state fica local e fora do Git.
- **É overengineering, e sabemos disso:** são nove recursos, um ambiente e uma pessoa. A AWS CLI bastaria. A escolha foi do usuário, para que o ambiente seja fácil de replicar depois.
- **Alternativas:** AWS CLI com JSON (escolha anterior); CloudFormation.
- **O que ganho:** recriar tudo com um comando, ver cada mudança antes de aplicar e remover tudo com `terraform destroy`, o que reduz o risco de recurso esquecido gerando custo.
- **O que perco:** mais uma ferramenta para instalar e explicar, e um state que precisa ser preservado. Ele contém o ID da conta e, se for perdido, o Terraform deixa de reconhecer os recursos e a limpeza volta a ser manual.
- **Tradeoff do `force_destroy`:** o `destroy` apaga o bucket mesmo com arquivos dentro. Só é aceitável porque os dados são sintéticos e podem ser reenviados.
- **Quando eu mudaria:** com mais de uma pessoa, o state iria para um backend remoto com trava. Se a replicação deixasse de importar, eu voltaria para a CLI.

### D5: log group criado antes, sem `logs:CreateLogGroup`
- **Escolha:** criar o log group pelo Terraform, antes da função, e não conceder essa ação à role.
- **Alternativas:** usar a política gerenciada `AWSLambdaBasicExecutionRole`.
- **O que ganho:** uma permissão a menos, logs restritos a um log group e retenção definida.
- **O que perco:** se o log group for apagado, a função não consegue recriá-lo.
- **Quando eu mudaria:** se o log group deixasse de ser criado pelo Terraform.
- **Resultado (24/12/2026):** a documentação consultada lista `logs:CreateLogGroup` entre as permissões necessárias e não diz se criar o grupo antes a dispensa. O teste comprovou que dispensa: os logs chegaram ao CloudWatch sem ela.

## Regras desta Parte
- O teste roda antes de existir evento no bucket. Com o evento ativo, uma escrita em `raw/` poderia disparar a própria função em loop.
- A escrita proibida do teste é em `raw/`. Assim, o teste prova que a função não altera os documentos originais nem dispara a si mesma.
- Os registros em `controle/ingestao/` não contam como dados na reconciliação da Parte 3.
- O objeto lido no teste precisa existir. Sem `s3:ListBucket`, o S3 também devolve 403 para objeto inexistente, e o resultado não provaria nada.
- A ação permitida precisa funcionar. Sem esse controle, uma role quebrada pareceria um acesso negado correto.
- Os objetos do teste são apagados no fim, para não entrarem nas contagens das Partes 1 a 3.
- Os recursos são criados e alterados somente pelo Terraform. A CLI serve para consultar, invocar a função e lidar com os objetos temporários do teste.
- As roles e as funções que já existiam na conta não são alteradas.

## Recursos, permissões e custo

| Recurso | Para que serve | Permissão necessária | Custo esperado | Como remover |
|---|---|---|---|---|
| Bucket S3 com bloqueio de acesso público e três prefixos | Guardar as três zonas | Usuário: criar e configurar o bucket | US$ 0,023 por GB-mês e US$ 0,005 por 1.000 PUT; os insumos somam cerca de 56 KB | `terraform destroy` |
| Role `horizonte-ingestao-role` e política inline | Identidade da função | Usuário: criar a role e repassá-la ao Lambda | Sem custo | `terraform destroy` |
| Log group `/aws/lambda/horizonte-ingestao` | Guardar os logs | Usuário: criar o grupo e definir a retenção | Dentro dos 5 GB mensais gratuitos | `terraform destroy` |
| Função `horizonte-ingestao` | Teste agora, ingestão na Parte 1 | Usuário: criar e invocar a função | Dentro do nível gratuito (1 milhão de requisições e 400.000 GB-s por mês) | `terraform destroy` |

Permissões da role da Lambda:

| Ação | Recurso | Por que é necessária |
|---|---|---|
| `s3:PutObject` | `controle/ingestao/*` | Gravar o registro de cada arquivo recebido |
| `logs:CreateLogStream` | Log group da função | Abrir o fluxo de log de cada ambiente de execução |
| `logs:PutLogEvents` | Log group da função | Gravar as linhas de log |

Permissões deixadas de fora: `s3:GetObject`, porque o evento já traz os metadados; `s3:ListBucket` e `s3:DeleteObject`, porque a função não lista nem apaga; `logs:CreateLogGroup`, pela decisão D5.

As duas políticas, já com os valores reais, foram validadas no IAM Access Analyzer em 24/12/2026, sem nenhum achado. A política de permissões foi validada de novo depois da mudança do prefixo de controle, também sem achados.

Preços do S3 consultados na AWS Price List em 23/12/2026. Níveis gratuitos consultados nas páginas de preços do Lambda e do CloudWatch na mesma data.

## Como recriar o ambiente

Pré-requisitos: Terraform 1.17 ou superior (série 1.x), AWS CLI, uv, a pasta `Insumos/` na raiz e um perfil com permissão para criar os recursos acima. O nome do bucket precisa ser único em toda a AWS.

```bash
export AWS_PROFILE=<perfil>
export AWS_REGION=us-east-1
export TF_VAR_bucket=<nome-do-bucket>
export TF_VAR_conta_do_layer_pandas=<conta-do-layer>  # desde a Parte 2
aws sso login

# na raiz do projeto: monta o pacote do assistente, exigido pelo plan
bash infra/empacotar_assistente.sh

cd infra
terraform init
terraform plan
terraform apply
cd ..

# carga dos insumos e geração das tabelas, depois do apply
aws s3 cp Insumos/metadados.csv s3://<nome-do-bucket>/raw/metadados.csv
aws s3 cp Insumos/corpus s3://<nome-do-bucket>/raw/corpus/ --recursive --exclude '*' --include '*.md'
aws lambda invoke --function-name horizonte-transformacao <arquivo-de-resposta>
```

Para remover tudo, inclusive os arquivos do bucket: `terraform destroy`, na mesma pasta e com o mesmo state.

## Mudanças em relação ao plano
- 23/12/2026, ainda no desenho: a proposta inicial da IA era criar uma Lambda temporária para o teste. O usuário propôs usar a mesma função, e a ideia foi adotada com a troca de código entre as Partes 0 e 1 (D3).
- 24/12/2026, na aprovação do plano: o usuário pediu o registro em `raw/ingestao/`, em vez de `trusted/ingestao/`. Como a função gravaria na zona que a dispara, com risco de loop, o usuário escolheu em seguida `trusted/controle/ingestao/` (D2).
- 24/12/2026, antes de criar qualquer recurso: a D4 mudou de AWS CLI com JSON para Terraform, por decisão do usuário. A IA havia recomendado a CLI por ser mais simples.
- 24/12/2026, depois da primeira execução: o registro de controle saiu de `trusted/controle/ingestao/` para `controle/ingestao/`, e a chave passou a incluir o etag, com escrita condicional (D2). A mudança segue uma orientação recebida do programa, que também sugeriu o DynamoDB como alternativa.

## Uso de IA

Ferramenta: Claude Code. Foi usada para comparar arquiteturas, escrever a política, o Terraform e o código do teste, e preparar os comandos. O usuário decidiu a arquitetura e executou na AWS a criação dos recursos, o teste e a limpeza.

| Sugestão da IA | Decisão | Motivo do usuário |
|---|---|---|
| A Lambda só registra metadados, sem ler o arquivo | Aceita | A função fica com um trabalho único e reduzido, e a política IAM fica mínima |
| Criar uma Lambda temporária para o teste de acesso negado | Rejeitada; o teste usa a mesma função | Não criar uma Lambda que não seria usada depois, com menos gasto (mesmo que quase irrisório), e manter o código do teste versionado no repositório |
| Criar os recursos com AWS CLI, por ser mais simples | Aceita no início e trocada por Terraform antes da criação | É mais fácil ver como a infraestrutura foi estruturada, replicar em outro lugar, mudar algo e versionar |

Como o resultado foi validado: políticas no IAM Access Analyzer; `terraform plan` conferido antes do `apply`; código do teste com `assert` e S3 simulado (`src/teste_acesso_negado/verificar_handler.py`); permissões com chamadas reais na AWS.

## Critério de pronto
- [x] Evidência em `saidas.md` com saída real
- [x] Nível 5 da rubrica conferido
- [x] Decisões e mudanças registradas
- [x] Uso de IA anotado

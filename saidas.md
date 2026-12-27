# Saídas: evidências por Parte

O ID da conta e o e-mail foram trocados por `<ID_DA_CONTA>` e `<EMAIL>`. As decisões de cada Parte estão em `docs/partes/`.

## Parte 0: setup

Executada em 24/12/2026, na região `us-east-1`. A infraestrutura foi criada com Terraform (`infra/`).

### 0.1 Acesso à conta

Comando: `aws sts get-caller-identity --query Arn --output text`

```text
arn:aws:sts::<ID_DA_CONTA>:assumed-role/AWSReservedSSO_AlunoAdmin_5c5988d68ee6bcb5/<EMAIL>
```

Essa é a identidade usada para criar os recursos. A função Lambda usa outra role, `horizonte-ingestao-role`, com a política mínima descrita em 0.3.

### 0.2 Bucket e prefixos

- Bucket: `horizonte-tech-rag-980ebe`
- Prefixos: `raw/` (dado original), `trusted/` (dado validado) e `refined/` (dado pronto para consumo)

Listagem com chave e tamanho em bytes. Os três objetos são marcadores vazios dos prefixos e não contam como documentos.

```text
raw/    0
refined/        0
trusted/        0
```

Os quatro bloqueios de acesso público estão ativos:

```json
{
    "PublicAccessBlockConfiguration": {
        "BlockPublicAcls": true,
        "IgnorePublicAcls": true,
        "BlockPublicPolicy": true,
        "RestrictPublicBuckets": true
    }
}
```

A criptografia padrão do bucket é `AES256` (SSE-S3):

```json
{
    "ServerSideEncryptionConfiguration": {
        "Rules": [
            {
                "ApplyServerSideEncryptionByDefault": {
                    "SSEAlgorithm": "AES256"
                },
                "BucketKeyEnabled": false,
                "BlockedEncryptionTypes": {
                    "EncryptionType": [
                        "SSE-C"
                    ]
                }
            }
        ]
    }
}
```

### 0.3 Política IAM da função Lambda

Texto de `infra/politica-lambda.json`. O Terraform preenche `${BUCKET}`, `${REGIAO}`, `${ID_CONTA}` e `${FUNCAO}` na criação.

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "GravarRegistroDeIngestao",
      "Effect": "Allow",
      "Action": "s3:PutObject",
      "Resource": "arn:aws:s3:::${BUCKET}/controle/ingestao/*"
    },
    {
      "Sid": "EscreverLogsDaFuncao",
      "Effect": "Allow",
      "Action": [
        "logs:CreateLogStream",
        "logs:PutLogEvents"
      ],
      "Resource": "arn:aws:logs:${REGIAO}:${ID_CONTA}:log-group:/aws/lambda/${FUNCAO}:*"
    }
  ]
}
```

Política de confiança (`infra/confianca-lambda.json`): somente o serviço Lambda pode assumir a role.

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Service": "lambda.amazonaws.com"
      },
      "Action": "sts:AssumeRole"
    }
  ]
}
```

As duas políticas foram validadas no IAM Access Analyzer (`validate-policy`), sem nenhum achado. A role não tem política gerenciada anexada (`"AttachedPolicies": []`).

### 0.4 Justificativa de cada permissão

| Ação | Recurso | Por que é necessária |
|---|---|---|
| `s3:PutObject` | `controle/ingestao/*` | Gravar o registro de metadados de cada arquivo recebido. O prefixo fica fora das três zonas, para não misturar controle com dado validado |
| `logs:CreateLogStream` | Log group da função | Abrir o fluxo de log de cada ambiente de execução |
| `logs:PutLogEvents` | Log group da função | Gravar as linhas de log no CloudWatch |

Permissões não concedidas:

| Ação | Por que ficou de fora |
|---|---|
| `s3:GetObject` | O evento do S3 já traz nome, tamanho, data e hora; a função não precisa ler o arquivo |
| `s3:ListBucket` e `s3:DeleteObject` | A função não lista nem apaga objetos |
| `logs:CreateLogGroup` | O Terraform cria o log group antes da função. Os logs em 0.6 mostram que ela funciona sem essa permissão |

### 0.5 Teste de acesso negado

O teste rodou dentro da própria função, com a mesma role que a ingestão vai usar (código em `src/teste_acesso_negado/handler.py`). São três chamadas reais ao S3: uma permitida, como controle, e duas fora da política. O objeto lido foi criado em `raw/` antes do teste.

Esta é a segunda execução do teste, feita depois que o registro de controle mudou de `trusted/controle/ingestao/` para `controle/ingestao/`. O motivo da mudança está na decisão D2 de `docs/partes/parte-0.md`.

Comando: `aws lambda invoke --function-name horizonte-ingestao <arquivo de resposta>`

```json
{
    "StatusCode": 200,
    "ExecutedVersion": "$LATEST"
}
```

Resposta da função:

```json
{
    "resultado_geral": "aprovado",
    "chamadas": [
        {
            "acao": "s3:PutObject",
            "chave": "controle/ingestao/teste-acesso-negado.json",
            "esperado": "permitido",
            "obtido": "permitido",
            "codigo_erro": null,
            "mensagem": null
        },
        {
            "acao": "s3:GetObject",
            "chave": "raw/teste-acesso-negado/objeto-existente.txt",
            "esperado": "negado",
            "obtido": "negado",
            "codigo_erro": "AccessDenied",
            "mensagem": "User: arn:aws:sts::<ID_DA_CONTA>:assumed-role/horizonte-ingestao-role/horizonte-ingestao is not authorized to perform: s3:GetObject on resource: \"arn:aws:s3:::horizonte-tech-rag-980ebe/raw/teste-acesso-negado/objeto-existente.txt\" because no identity-based policy allows the s3:GetObject action"
        },
        {
            "acao": "s3:PutObject",
            "chave": "raw/teste-acesso-negado/escrita-proibida.txt",
            "esperado": "negado",
            "obtido": "negado",
            "codigo_erro": "AccessDenied",
            "mensagem": "User: arn:aws:sts::<ID_DA_CONTA>:assumed-role/horizonte-ingestao-role/horizonte-ingestao is not authorized to perform: s3:PutObject on resource: \"arn:aws:s3:::horizonte-tech-rag-980ebe/raw/teste-acesso-negado/escrita-proibida.txt\" because no identity-based policy allows the s3:PutObject action"
        }
    ]
}
```

Resultado: a escrita prevista funcionou, e as duas ações fora da política foram negadas. A mensagem confirma que a causa é a ausência de permissão na política da role.

Listagem logo após o teste. O objeto `escrita-proibida.txt` não foi criado:

```text
controle/ingestao/teste-acesso-negado.json      26
raw/    0
raw/teste-acesso-negado/objeto-existente.txt    17
refined/        0
trusted/        0
```

### 0.6 Registro no CloudWatch

Log group `/aws/lambda/horizonte-ingestao`, com retenção de 14 dias. Trecho da execução do teste, sem as linhas das três chamadas, que repetem o conteúdo de 0.5:

```text
2026-12-24T15:45:28 START RequestId: c4a36dd0-9192-45ed-8fdb-d61c5f5d1a6c Version: $LATEST
2026-12-24T15:45:31 [INFO]      2026-12-24T15:45:31.002Z        c4a36dd0-9192-45ed-8fdb-d61c5f5d1a6c    {"resultado_geral": "aprovado"}
2026-12-24T15:45:31 END RequestId: c4a36dd0-9192-45ed-8fdb-d61c5f5d1a6c
2026-12-24T15:45:31 REPORT RequestId: c4a36dd0-9192-45ed-8fdb-d61c5f5d1a6c      Duration: 2919.43 ms    Billed Duration: 3227 ms    Memory Size: 128 MB     Max Memory Used: 93 MB  Init Duration: 307.26 ms
```

### 0.7 Limpeza dos objetos de teste

```text
delete: s3://horizonte-tech-rag-980ebe/raw/teste-acesso-negado/objeto-existente.txt
delete: s3://horizonte-tech-rag-980ebe/controle/ingestao/teste-acesso-negado.json
raw/    0
refined/        0
trusted/        0
```

O bucket, a role, o log group e a função continuam ativos para a Parte 1.

## Parte 1: ingestão por evento

Executada em 27/12/2026, na região `us-east-1`. O evento, a permissão de invocação e o código novo da função foram aplicados com Terraform (`2 added, 1 changed, 0 destroyed`). A role e a política da Parte 0 não mudaram.

### 1.1 Configuração do evento

Todo objeto criado em `raw/` invoca a função `horizonte-ingestao`. O filtro de prefixo impede que os registros gravados em `controle/` disparem a função de novo.

Comando: `aws s3api get-bucket-notification-configuration --bucket <bucket>`

```json
{
    "LambdaFunctionConfigurations": [
        {
            "Id": "tf-s3-lambda-20261227145944919900000001",
            "LambdaFunctionArn": "arn:aws:lambda:us-east-1:<ID_DA_CONTA>:function:horizonte-ingestao",
            "Events": [
                "s3:ObjectCreated:*"
            ],
            "Filter": {
                "Key": {
                    "FilterRules": [
                        {
                            "Name": "Prefix",
                            "Value": "raw/"
                        }
                    ]
                }
            }
        }
    ]
}
```

Permissão de invocação: somente o S3, a partir deste bucket e desta conta, pode invocar a função por esta política.

Comando: `aws lambda get-policy --function-name horizonte-ingestao --query Policy --output text`

```json
{
    "Version": "2012-10-17",
    "Id": "default",
    "Statement": [
        {
            "Sid": "terraform-efb45ac383c1e8bfb8d9d3b195",
            "Effect": "Allow",
            "Principal": {
                "Service": "s3.amazonaws.com"
            },
            "Action": "lambda:InvokeFunction",
            "Resource": "arn:aws:lambda:us-east-1:<ID_DA_CONTA>:function:horizonte-ingestao",
            "Condition": {
                "StringEquals": {
                    "AWS:SourceAccount": "<ID_DA_CONTA>"
                },
                "ArnLike": {
                    "AWS:SourceArn": "arn:aws:s3:::horizonte-tech-rag-980ebe"
                }
            }
        }
    ]
}
```

### 1.2 Arquivos enviados e registro de cada um

Primeiro foi enviado `metadados.csv`, para conferir o fluxo com um arquivo só. Depois foram enviados os 12 documentos:

```text
aws s3 cp Insumos/metadados.csv s3://<bucket>/raw/metadados.csv
aws s3 cp Insumos/corpus s3://<bucket>/raw/corpus/ --recursive --exclude '*' --include '*.md'
```

Arquivos em `raw/`, com tamanho em bytes e data de modificação, sem o marcador vazio do prefixo. Total: 13.

```text
raw/corpus/FAQ-001_perguntas_frequentes.md	893	2026-12-27T15:06:04+00:00
raw/corpus/POL-001_onboarding.md	986	2026-12-27T15:06:05+00:00
raw/corpus/POL-002_ferias.md	806	2026-12-27T15:06:05+00:00
raw/corpus/POL-003_beneficios.md	809	2026-12-27T15:06:05+00:00
raw/corpus/POL-004_home_office_v1_REVOGADA.md	607	2026-12-27T15:06:05+00:00
raw/corpus/POL-005_trabalho_hibrido_v2.md	742	2026-12-27T15:06:05+00:00
raw/corpus/POL-006_reembolso.md	763	2026-12-27T15:06:05+00:00
raw/corpus/POL-007_avaliacao_desempenho.md	727	2026-12-27T15:06:05+00:00
raw/corpus/POL-008_desligamento.md	726	2026-12-27T15:06:05+00:00
raw/corpus/POL-009_seguranca_informacao.md	969	2026-12-27T15:06:05+00:00
raw/corpus/POL-010_treinamento.md	617	2026-12-27T15:06:05+00:00
raw/corpus/POL-011_codigo_conduta.md	714	2026-12-27T15:06:05+00:00
raw/metadados.csv	1402	2026-12-27T15:04:15+00:00
```

Registros em `controle/ingestao/`, um por arquivo. Total: 13.

```text
controle/ingestao/corpus/FAQ-001_perguntas_frequentes.md/45a557936bf519406207b946cc5de729.json	169	2026-12-27T15:06:06+00:00
controle/ingestao/corpus/POL-001_onboarding.md/81d12cf8e5d5bcf69108e7c6d8ee4262.json	159	2026-12-27T15:06:09+00:00
controle/ingestao/corpus/POL-002_ferias.md/935e494ab8a0e0d9dd754a420f549b01.json	155	2026-12-27T15:06:09+00:00
controle/ingestao/corpus/POL-003_beneficios.md/408d27c47ead02650082a089ade3f847.json	159	2026-12-27T15:06:09+00:00
controle/ingestao/corpus/POL-004_home_office_v1_REVOGADA.md/35ecbb0b2206e8cdf921760f944daa20.json	172	2026-12-27T15:06:09+00:00
controle/ingestao/corpus/POL-005_trabalho_hibrido_v2.md/f547bd5eecc00772f471d58244009f0c.json	168	2026-12-27T15:06:09+00:00
controle/ingestao/corpus/POL-006_reembolso.md/c311b8bd53f124a4b1eeae9a0f1da0ff.json	158	2026-12-27T15:06:07+00:00
controle/ingestao/corpus/POL-007_avaliacao_desempenho.md/d85eec9c4b3952cbc3c73af35c7c1b59.json	169	2026-12-27T15:06:10+00:00
controle/ingestao/corpus/POL-008_desligamento.md/525ad874cdf77381ac2e657c2c201568.json	161	2026-12-27T15:06:10+00:00
controle/ingestao/corpus/POL-009_seguranca_informacao.md/a458e6d9dddfc5057777a8c52c4f3fcc.json	169	2026-12-27T15:06:10+00:00
controle/ingestao/corpus/POL-010_treinamento.md/45831ef1a1c300a4aba734faa5f13abc.json	160	2026-12-27T15:06:09+00:00
controle/ingestao/corpus/POL-011_codigo_conduta.md/e563626cd6332b8133e079c3fe9f5b27.json	163	2026-12-27T15:06:09+00:00
controle/ingestao/metadados.csv/781eb59c9ab2d8d974ed6f71365f1b84.json	145	2026-12-27T15:04:20+00:00
```

Conteúdo do registro de `metadados.csv`:

```json
{"chave": "raw/metadados.csv", "tamanho_bytes": 1402, "data_hora_evento": "2026-12-27T15:04:15.000Z", "etag": "781eb59c9ab2d8d974ed6f71365f1b84"}
```

O etag dos 13 registros foi comparado com o MD5 dos arquivos locais, e os 13 são iguais.

### 1.3 Trecho do log no CloudWatch

Log group `/aws/lambda/horizonte-ingestao`. Execução completa para `metadados.csv`, sem a linha de início do ambiente:

```text
2026-12-27T15:04:16 START RequestId: 68194639-d96d-42c5-9a9b-4b0b537e998e Version: $LATEST
2026-12-27T15:04:19 [INFO]	2026-12-27T15:04:19.652Z	68194639-d96d-42c5-9a9b-4b0b537e998e	{"chave": "raw/metadados.csv", "tamanho_bytes": 1402, "data_hora_evento": "2026-12-27T15:04:15.000Z", "etag": "781eb59c9ab2d8d974ed6f71365f1b84", "chave_registro": "controle/ingestao/metadados.csv/781eb59c9ab2d8d974ed6f71365f1b84.json", "situacao": "registrado"}
2026-12-27T15:04:19 END RequestId: 68194639-d96d-42c5-9a9b-4b0b537e998e
2026-12-27T15:04:19 REPORT RequestId: 68194639-d96d-42c5-9a9b-4b0b537e998e	Duration: 2789.01 ms	Billed Duration: 3128 ms	Memory Size: 128 MB	Max Memory Used: 93 MB	Init Duration: 338.79 ms
```

Linhas de log por arquivo, contadas depois da carga e antes do reenvio de 1.4. Todas com situação `registrado`:

```text
      1 "chave": "raw/corpus/FAQ-001_perguntas_frequentes.md"
      1 "chave": "raw/corpus/POL-001_onboarding.md"
      1 "chave": "raw/corpus/POL-002_ferias.md"
      1 "chave": "raw/corpus/POL-003_beneficios.md"
      1 "chave": "raw/corpus/POL-004_home_office_v1_REVOGADA.md"
      1 "chave": "raw/corpus/POL-005_trabalho_hibrido_v2.md"
      1 "chave": "raw/corpus/POL-006_reembolso.md"
      1 "chave": "raw/corpus/POL-007_avaliacao_desempenho.md"
      1 "chave": "raw/corpus/POL-008_desligamento.md"
      1 "chave": "raw/corpus/POL-009_seguranca_informacao.md"
      1 "chave": "raw/corpus/POL-010_treinamento.md"
      1 "chave": "raw/corpus/POL-011_codigo_conduta.md"
      1 "chave": "raw/metadados.csv"
```

### 1.4 Reprocessamento sem duplicação

O arquivo `POL-002_ferias.md` foi enviado uma segunda vez, sem alteração:

```text
aws s3 cp Insumos/corpus/POL-002_ferias.md s3://<bucket>/raw/corpus/POL-002_ferias.md
```

Log dos dois envios. O etag é o mesmo, e a situação muda de `registrado` para `ja_processado`:

```text
2026-12-27T15:06:08 [INFO]	2026-12-27T15:06:08.679Z	39eefc94-406e-455d-a649-e75374582f3b	{"chave": "raw/corpus/POL-002_ferias.md", "tamanho_bytes": 806, "data_hora_evento": "2026-12-27T15:06:04.130Z", "etag": "935e494ab8a0e0d9dd754a420f549b01", "chave_registro": "controle/ingestao/corpus/POL-002_ferias.md/935e494ab8a0e0d9dd754a420f549b01.json", "situacao": "registrado"}
2026-12-27T15:06:58 [INFO]	2026-12-27T15:06:58.721Z	52387ecf-8b6c-4217-b9e4-ffbdb8374fc8	{"chave": "raw/corpus/POL-002_ferias.md", "tamanho_bytes": 806, "data_hora_evento": "2026-12-27T15:06:57.842Z", "etag": "935e494ab8a0e0d9dd754a420f549b01", "chave_registro": "controle/ingestao/corpus/POL-002_ferias.md/935e494ab8a0e0d9dd754a420f549b01.json", "situacao": "ja_processado"}
```

Comparação da lista de registros (chave, tamanho e data) antes e depois do reenvio, com `diff`:

```text
antes: 13
depois: 13
registros inalterados
```

O arquivo em `raw/` foi regravado às 15:06:58, mas o registro continua com a data do primeiro envio:

```text
controle/ingestao/corpus/POL-002_ferias.md/935e494ab8a0e0d9dd754a420f549b01.json	155	2026-12-27T15:06:09+00:00
raw/corpus/POL-002_ferias.md	806	2026-12-27T15:06:58+00:00
```

Resultado: o reprocessamento não duplicou nem alterou o registro. A função grava com `If-None-Match: *`, e o S3 recusa a gravação quando a chave já existe. O motivo da escolha está na decisão D4 de `docs/partes/parte-1.md`.

Depois da revisão do código, a função foi publicada de novo no mesmo dia (`0 added, 1 changed, 0 destroyed`), com o nome do arquivo no log de falha e a recusa de chaves fora de `raw/`. O mesmo arquivo foi enviado mais uma vez, para repetir o teste com a versão final:

```text
2026-12-27T17:09:25 [INFO]	2026-12-27T17:09:25.227Z	695a49c4-9a60-4a26-b0fb-5a04c8a113d6	{"chave": "raw/corpus/POL-002_ferias.md", "tamanho_bytes": 806, "data_hora_evento": "2026-12-27T17:09:20.698Z", "etag": "935e494ab8a0e0d9dd754a420f549b01", "chave_registro": "controle/ingestao/corpus/POL-002_ferias.md/935e494ab8a0e0d9dd754a420f549b01.json", "situacao": "ja_processado"}
antes: 13  depois: 13
registros inalterados
```

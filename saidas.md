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

## Parte 2: catálogo e consultas

Executada em 28/12/2026, na região `us-east-1`. A função, o catálogo e o workgroup foram criados com Terraform (`10 added, 0 changed, 0 destroyed`), e o `plan` seguinte mostrou `No changes`. Os recursos das Partes 0 e 1 não mudaram.

### 2.1 Tabelas, esquema e partições

Banco `horizonte_tech` no Glue Data Catalog, com as tabelas `documentos` e `chunks`. O esquema foi declarado no Terraform, sem crawler (decisão D4 de `docs/partes/parte-2.md`).

Comando: `aws glue get-tables --database-name horizonte_tech`, com a saída resumida por `--query`:

```text
{"tabela": "chunks", "local": "s3://horizonte-tech-rag-980ebe/trusted/chunks/", "colunas": [["doc_id", "string"], ["secao", "string"], ["texto", "string"]], "particao": [["status", "string"]]}
{"tabela": "documentos", "local": "s3://horizonte-tech-rag-980ebe/trusted/documentos/", "colunas": [["doc_id", "string"], ["titulo", "string"], ["area_responsavel", "string"], ["vigencia_inicio", "date"], ["versao", "string"], ["status", "string"], ["arquivo", "string"]], "particao": []}
```

Partições de `chunks`, com `aws glue get-partitions`:

```text
revogada	s3://horizonte-tech-rag-980ebe/trusted/chunks/status=revogada/
vigente	s3://horizonte-tech-rag-980ebe/trusted/chunks/status=vigente/
```

Workgroup `horizonte-tech`: configuração obrigatória, limite de 10 MB por consulta e resultados fora das três zonas.

```text
True	10485760	s3://horizonte-tech-rag-980ebe/athena-resultados/
```

### 2.2 Geração das tabelas

A função `horizonte-transformacao` lê `raw/` e grava as duas tabelas em Parquet.

Comando: `aws lambda invoke --function-name horizonte-transformacao <arquivo-de-resposta>`

```text
200	None
{"trusted/documentos/documentos.parquet": 12, "trusted/chunks/status=vigente/chunks.parquet": 43, "trusted/chunks/status=revogada/chunks.parquet": 3}
```

Log no CloudWatch, no grupo `/aws/lambda/horizonte-transformacao`, sem as linhas de início:

```text
2026-12-28T16:40:20 [INFO]	2026-12-28T16:40:20.466Z	28531e26-e796-47af-b158-ce475017de2a	{"chave": "trusted/documentos/documentos.parquet", "linhas": 12, "tamanho_bytes": 5396}
2026-12-28T16:40:20 [INFO]	2026-12-28T16:40:20.521Z	28531e26-e796-47af-b158-ce475017de2a	{"chave": "trusted/chunks/status=vigente/chunks.parquet", "linhas": 43, "tamanho_bytes": 7334}
2026-12-28T16:40:20 [INFO]	2026-12-28T16:40:20.554Z	28531e26-e796-47af-b158-ce475017de2a	{"chave": "trusted/chunks/status=revogada/chunks.parquet", "linhas": 3, "tamanho_bytes": 2963}
2026-12-28T16:40:20 END RequestId: 28531e26-e796-47af-b158-ce475017de2a
2026-12-28T16:40:20 REPORT RequestId: 28531e26-e796-47af-b158-ce475017de2a	Duration: 1727.09 ms	Billed Duration: 4106 ms	Memory Size: 512 MB	Max Memory Used: 211 MB	Init Duration: 2378.74 ms
```

Resultado: 12 documentos e 46 chunks, 43 vigentes e 3 revogados.

### 2.3 As três consultas

Executadas no workgroup `horizonte-tech`. Os dados varridos vêm de `Statistics.DataScannedInBytes`, em `aws athena get-query-execution`. A primeira linha de cada resultado é o cabeçalho.

#### Consulta 1: documentos vigentes por área

Arquivo: `sql/01_politicas_vigentes_por_area.sql`

```sql
-- Quantos documentos vigentes cada área mantém, e qual a vigência mais antiga?
SELECT area_responsavel,
       count(*) AS quantidade,
       min(vigencia_inicio) AS vigencia_mais_antiga
FROM documentos
WHERE status = 'vigente'
GROUP BY area_responsavel
ORDER BY quantidade DESC, area_responsavel
```

Dados varridos: 396 bytes.

```text
area_responsavel | quantidade | vigencia_mais_antiga
Pessoas e Cultura | 8 | 2026-01-01
Compliance | 1 | 2026-01-01
Financeiro | 1 | 2026-01-01
Segurança da Informação | 1 | 2026-01-01
```

#### Consulta 2: seções por documento, com as duas tabelas

Arquivo: `sql/02_secoes_por_documento.sql`

```sql
-- Algum documento ficou sem conteúdo no catálogo?
SELECT d.doc_id,
       d.titulo,
       d.status,
       count(c.secao) AS secoes,
       coalesce(sum(length(c.texto)), 0) AS total_caracteres
FROM documentos d
LEFT JOIN chunks c ON c.doc_id = d.doc_id
GROUP BY d.doc_id, d.titulo, d.status
ORDER BY d.doc_id
```

Dados varridos: 6.549 bytes.

```text
doc_id | titulo | status | secoes | total_caracteres
FAQ-001 | Perguntas Frequentes de Novos Colaboradores | vigente | 6 | 438
POL-001 | Política de Onboarding | vigente | 3 | 729
POL-002 | Política de Férias | vigente | 4 | 521
POL-003 | Política de Benefícios | vigente | 4 | 511
POL-004 | Política de Home Office (versão 1) | revogada | 3 | 302
POL-005 | Política de Trabalho Híbrido (versão 2) | vigente | 3 | 423
POL-006 | Política de Reembolso de Despesas | vigente | 4 | 468
POL-007 | Política de Avaliação de Desempenho | vigente | 4 | 457
POL-008 | Política de Desligamento | vigente | 4 | 442
POL-009 | Política de Segurança da Informação | vigente | 4 | 609
POL-010 | Política de Treinamento e Desenvolvimento | vigente | 3 | 346
POL-011 | Código de Conduta e Canal de Denúncias | vigente | 4 | 409
```

#### Consulta 3: regras vigentes de trabalho remoto, com as duas tabelas

Arquivo: `sql/03_regras_vigentes_trabalho_remoto.sql`

```sql
-- O que as regras vigentes dizem sobre trabalho remoto, e quem responde por elas?
SELECT c.doc_id,
       d.titulo,
       d.area_responsavel,
       c.secao,
       c.texto
FROM chunks c
JOIN documentos d ON d.doc_id = c.doc_id
WHERE c.status = 'vigente'
  AND lower(c.texto) LIKE '%remot%'
ORDER BY c.doc_id, c.secao
```

Dados varridos: 5.890 bytes.

```text
doc_id | titulo | area_responsavel | secao | texto
FAQ-001 | Perguntas Frequentes de Novos Colaboradores | Pessoas e Cultura | Posso trabalhar remoto todos os dias? | Não. A regra vigente permite até 3 dias remotos por semana. Veja a POL-005.
POL-003 | Política de Benefícios | Pessoas e Cultura | Auxílio para trabalho remoto | O auxílio para trabalho remoto segue a regra da política de trabalho híbrido vigente. Consulte a POL-005.
POL-005 | Política de Trabalho Híbrido (versão 2) | Pessoas e Cultura | Auxílio para trabalho remoto | O auxílio para trabalho remoto é de 120 reais por mês. O valor é pago junto com o salário e não depende do número de dias remotos.
POL-005 | Política de Trabalho Híbrido (versão 2) | Pessoas e Cultura | Regra de trabalho remoto | O colaborador pode trabalhar de forma remota em até 3 dias por semana. Os dias presenciais obrigatórios são terça-feira e quinta-feira.
```

Na consulta 2, a soma da coluna `secoes` é 46. Na consulta 3, a POL-004 não aparece, porque está revogada.

### 2.4 Efeito do filtro de partição

#### Leitura do corpus, sem filtro de documento

É a leitura prevista para o assistente na Parte 4. A consulta é a mesma, com e sem o filtro de `status`. A linha 06c mostra o outro valor da partição.

```sql
-- Qual é o corpus completo? Sem filtrar a partição.
SELECT doc_id, secao, texto
FROM chunks
ORDER BY doc_id, secao
```

```sql
-- Qual é o corpus que o assistente pode usar? Filtrando a partição vigente.
SELECT doc_id, secao, texto
FROM chunks
WHERE status = 'vigente'
ORDER BY doc_id, secao
```

```sql
-- O que já saiu de vigor? Filtrando a partição revogada.
SELECT doc_id, secao, texto
FROM chunks
WHERE status = 'revogada'
ORDER BY doc_id, secao
```

| Consulta | Filtro | Registros | Dados varridos (bytes) | Redução |
|---|---|---|---|---|
| 06a | nenhum | 46 | 5.854 | não se aplica |
| 06b | `status = 'vigente'` | 43 | 5.037 | 14,0% |
| 06c | `status = 'revogada'` | 3 | 817 | 86,0% |

Os registros de 06b e 06c, juntos, são os mesmos de 06a.

#### Leitura de um documento

Cada par é a mesma consulta, com e sem o filtro de `status`.

```sql
-- O que diz a POL-004? Sem filtrar a partição.
SELECT secao, texto
FROM chunks
WHERE doc_id = 'POL-004'
ORDER BY secao
```

```sql
-- O que diz a POL-004? Filtrando a partição revogada.
SELECT secao, texto
FROM chunks
WHERE doc_id = 'POL-004' AND status = 'revogada'
ORDER BY secao
```

Resultado, igual nas duas:

```text
secao | texto
Auxílio | Não há auxílio financeiro para trabalho remoto nesta versão da política.
Equipamento | A empresa fornece apenas o notebook corporativo. Outros equipamentos são de responsabilidade do colaborador.
Regra de trabalho remoto | O colaborador pode trabalhar de forma remota em até 2 dias por semana. Os dias remotos são combinados com o gestor direto.
```

```sql
-- O que diz a POL-005? Sem filtrar a partição.
SELECT secao, texto
FROM chunks
WHERE doc_id = 'POL-005'
ORDER BY secao
```

```sql
-- O que diz a POL-005? Filtrando a partição vigente, o filtro do assistente.
SELECT secao, texto
FROM chunks
WHERE doc_id = 'POL-005' AND status = 'vigente'
ORDER BY secao
```

Resultado, igual nas duas:

```text
secao | texto
Auxílio para trabalho remoto | O auxílio para trabalho remoto é de 120 reais por mês. O valor é pago junto com o salário e não depende do número de dias remotos.
Equipamento | A empresa fornece notebook corporativo, monitor externo e cadeira ergonômica. O pedido de equipamento é feito no portal de TI e atendido em até 15 dias úteis.
Regra de trabalho remoto | O colaborador pode trabalhar de forma remota em até 3 dias por semana. Os dias presenciais obrigatórios são terça-feira e quinta-feira.
```

| Par | Sem o filtro (bytes) | Com o filtro (bytes) | Redução |
|---|---|---|---|
| 04, POL-004 | 893 | 817 | 8,5% |
| 05, POL-005 | 5.113 | 5.113 | 0,0% |

Aqui, a partição quase não ajuda. A explicação provável é que o Athena usa as estatísticas e o dicionário de `doc_id`, gravados em cada Parquet, para pular o arquivo que não tem o documento. Os tamanhos são compatíveis: a diferença de 76 bytes no par 04 é o tamanho do dicionário de `doc_id` do arquivo vigente, medido em um Parquet gerado localmente com o mesmo código.

#### Justificativa da coluna de partição

O assistente só pode responder com documentos vigentes, então o filtro por `status` aparece em toda leitura de consumo. A economia com `vigente` é pequena hoje, porque só 3 dos 46 chunks são revogados. Ela cresce a cada versão de política que for revogada. Neste volume, o valor cobrado não muda, porque o Athena cobra no mínimo 10 MB por consulta.

### 2.5 Reexecução sem duplicação

A função foi invocada de novo, sem mudança em `raw/`. Objetos em `trusted/`, com tamanho, etag e data:

```text
antes
trusted/chunks/status=revogada/chunks.parquet	2963	"2c543c63c27f312795746e433a29ca66"	2026-12-28T16:40:21+00:00
trusted/chunks/status=vigente/chunks.parquet	7334	"a928ff88adaf261574e96ceb106d3081"	2026-12-28T16:40:21+00:00
trusted/documentos/documentos.parquet	5396	"2b9dc4ee2aaf4c8192fa3b7fc9e79bed"	2026-12-28T16:40:21+00:00
depois
trusted/chunks/status=revogada/chunks.parquet	2963	"2c543c63c27f312795746e433a29ca66"	2026-12-28T17:28:17+00:00
trusted/chunks/status=vigente/chunks.parquet	7334	"a928ff88adaf261574e96ceb106d3081"	2026-12-28T17:28:17+00:00
trusted/documentos/documentos.parquet	5396	"2b9dc4ee2aaf4c8192fa3b7fc9e79bed"	2026-12-28T17:28:17+00:00
```

Resultado: a data mudou, o que mostra que os arquivos foram regravados. As três chaves, os tamanhos e os etags são os mesmos. A consulta 2 deu o mesmo resultado antes e depois, com 12 documentos e 46 seções.

### 2.6 Permissões simuladas da função

Simulação da política real da role, com `aws iam simulate-principal-policy`. Não é uma chamada real ao S3: o teste real de acesso negado, feito com a role da ingestão, está em 0.5.

| Ação | Recurso | Decisão |
|---|---|---|
| `s3:GetObject` | `raw/metadados.csv` | allowed |
| `s3:PutObject` | `trusted/documentos/documentos.parquet` | allowed |
| `s3:ListBucket` | bucket, prefixo `raw/corpus/` | allowed |
| `s3:PutObject` | `raw/metadados.csv` | implicitDeny |
| `s3:PutObject` | `controle/ingestao/teste.json` | implicitDeny |
| `s3:DeleteObject` | `trusted/documentos/documentos.parquet` | implicitDeny |
| `s3:ListBucket` | bucket, prefixo `trusted/` | implicitDeny |

### 2.7 Republicação depois da revisão do código

A função foi publicada de novo com Terraform em 28/12/2026. A nova versão recusa `doc_id` ou `arquivo` repetido no CSV e informa nos erros o documento ou a chave que falhou.

Comando: `aws lambda get-function-configuration --function-name horizonte-transformacao`, com a saída resumida por `--query`:

```text
{
    "modificada": "2026-12-28T17:52:49.000+0000",
    "sha": "cmVzm0oszFndqTZbhfp1nUoZHtd/A0VGzk50N6k8b5E=",
    "estado": "Active",
    "atualizacao": "Successful"
}
```

O hash é igual ao do pacote local, gerado com o código deste repositório. As execuções mostradas em 2.2 e 2.5 são da versão anterior.

A versão final foi executada em seguida, com `aws lambda invoke`:

```text
{
    "StatusCode": 200,
    "ExecutedVersion": "$LATEST"
}
{"trusted/documentos/documentos.parquet": 12, "trusted/chunks/status=vigente/chunks.parquet": 43, "trusted/chunks/status=revogada/chunks.parquet": 3}
```

Objetos em `trusted/` depois da execução:

```text
trusted/chunks/status=revogada/chunks.parquet	2963	"2c543c63c27f312795746e433a29ca66"	2026-12-28T18:06:47+00:00
trusted/chunks/status=vigente/chunks.parquet	7334	"a928ff88adaf261574e96ceb106d3081"	2026-12-28T18:06:47+00:00
trusted/documentos/documentos.parquet	5396	"2b9dc4ee2aaf4c8192fa3b7fc9e79bed"	2026-12-28T18:06:47+00:00
```

Resultado: as contagens, os tamanhos e os etags são os mesmos de 2.5. A correção não alterou os dados gravados.

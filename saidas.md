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

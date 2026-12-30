# Assistente RAG da Horizonte Tech na AWS

Desafio 1 da Fase 2. As evidências de cada Parte estão em `saidas.md`, e as decisões detalhadas, em `docs/partes/`.

O assistente responde perguntas de colaboradores sobre as políticas internas da Horizonte Tech, uma empresa fictícia. A busca por TF-IDF encontra o trecho vigente mais parecido com a pergunta, e o Amazon Bedrock escreve a resposta a partir dele, com a fonte e o score. Sem um trecho acima do score mínimo, a resposta é `nao_encontrado`.

## Fluxo

```text
raw/ -> Lambda de ingestão -> registro em controle/
raw/ -> Lambda de transformação (por comando) -> trusted/
trusted/ -> Athena (catálogo no Glue)
trusted/ -> Lambda do assistente -> Bedrock
```

## Mapa de pastas

| Caminho | Conteúdo |
|---|---|
| `saidas.md` | Evidências, por Parte |
| `reflexao.md` | Reflexão |
| `infra/` | Terraform e políticas IAM |
| `src/` | Código das Lambdas e do assistente |
| `sql/` | Consultas do Athena |
| `comparar.py` | Compara as duas versões do assistente na AWS |
| `custo-mensal-calculado.csv` | Exportação do Pricing Calculator |
| `docs/partes/` | Decisões de cada Parte |
| `docs/bootcamp/` e `notebooks/` | Material do desafio anterior |

## Como rodar

A pasta `Insumos/` não está no repositório. Antes de rodar, extraia a pasta do pacote do programa na raiz do projeto.

Com o [uv](https://docs.astral.sh/uv/), na raiz:

```bash
uv sync
uv run main.py  # avalia a busca local com o gabarito, sem AWS
```

Verificações locais, com AWS simulada:

```bash
python3 src/lambda_ingestao/verificar_ingestao.py
python3 src/teste_acesso_negado/verificar_handler.py
uv run python -B src/lambda_assistente/verificar_assistente.py
uv run --with pandas==3.1.2 --with pyarrow==24.0.0 python -B src/lambda_transformacao/verificar_transformacao.py
```

`uv run comparar.py` chama a AWS e **gera custo**. Exige o ambiente criado, credenciais válidas (`AWS_PROFILE`) e a variável `AWS_REGION`.

## Decisões

### Infraestrutura com Terraform

A infraestrutura é criada com Terraform, na pasta `infra/`.

- **Por quê:** é mais fácil ver como a infraestrutura foi estruturada, replicar em outro lugar, mudar algo e versionar.
- **O que se perde:** é mais uma ferramenta para instalar e um arquivo de estado para preservar. Para um ambiente deste tamanho, a AWS CLI bastaria.
- **Credenciais:** são temporárias, obtidas por SSO com o perfil `AlunoAdmin`. Não há usuário do IAM nem chave permanente.
- **Fora do repositório:** as credenciais e o arquivo de estado (`terraform.tfstate`), que contém o ID da conta.
- **Evidência:** o código Terraform não a substitui. A política IAM, a configuração do evento e os logs são registrados em texto no `saidas.md`.
- **Remoção:** só os resultados do Athena e os 2 objetos do teste de acesso negado foram apagados. O restante continua ativo e sai com `terraform destroy`, seguido de conferência no console, em `us-east-1`.

Os comandos para recriar o ambiente estão em `docs/partes/parte-0.md`.

### Controle de idempotência fora das três zonas

O registro de cada arquivo recebido fica em `controle/ingestao/`, e não em `trusted/`, que guarda somente dado validado. A escrita condicional do S3 evita registros duplicados sem adicionar outro serviço, como o DynamoDB. Os tradeoffs estão na decisão D2 de `docs/partes/parte-0.md`.

### Ingestão por evento direto do S3

A chegada de um arquivo em `raw/` dispara a Lambda de ingestão sem intermediário.

- **Por quê:** é o que o desafio pede, com menos peças para configurar e pagar.
- **O que se perde:** com o EventBridge, seria mais fácil mudar regras e ligar outras funções ao mesmo arquivo. Ele ficou em `docs/melhorias-futuras.md`.

### Tabelas em Parquet, com catálogo no Terraform e sem crawler

Uma segunda Lambda, rodada por comando, gera `documentos` e `chunks` em `trusted/`. A tabela `chunks` é particionada por `status`.

- **Por quê:** o schema declarado serve de referência para validar o dado, e não há cobrança por execução de crawler. A partição separa as regras em vigor das revogadas: na leitura do corpus, a consulta varreu 5.037 bytes só com os vigentes, contra 5.854 sem filtro.
- **O que se perde:** uma coluna nova exige mudar o Terraform, e um documento novo só aparece nas tabelas depois do comando.

### Dado com defeito bloqueia a publicação

As quatro verificações e a reconciliação são consultas SQL no Athena. A transformação também valida o dado antes de gravar.

- **Por quê:** um erro não chega ao assistente, e a última versão boa das tabelas continua valendo.
- **O que se perde:** um único documento com problema segura todos os outros. Com muitos documentos, uma quarentena seria melhor.

### Assistente em Lambda, com Amazon Nova Lite

A função lê só os documentos vigentes de `trusted/`, busca com `buscar()`, sem alteração, e pede ao modelo que escreva a resposta.

- **Por quê:** tudo roda na nuvem, com permissões próprias, e um modelo de baixo custo foi suficiente: nas 9 perguntas com resposta, 6 fiéis, 3 parciais e nenhuma infiel.
- **O que se perde:** a primeira execução leva cerca de 6 s a mais, e a resposta gerada pode omitir condições que a extrativa mostra, como na P02. Na rodada de 29/12/2026, antes do guardrail e com uma medição por pergunta, a mediana foi de 440 ms, contra 92 ms da extrativa.

### Guardrail no assistente

O assistente usa um guardrail do Amazon Bedrock que bloqueia o tema investimentos, conteúdo nocivo e ataques ao prompt.

- **Por quê:** é uma barreira que não depende de o modelo seguir a instrução. Quando bloqueia a pergunta, o modelo nem é chamado.
- **O que ficou de fora:** os temas médico e jurídico. O jurídico bloqueava uma pergunta legítima sobre retaliação, e o modelo sozinho já recusava quase tudo.
- **O que se perde:** em outra rodada, em 30/12/2026, também com uma medição por pergunta, a mediana da resposta gerada subiu de 432 para 1.701 ms, e o guardrail custa cerca de 40 vezes mais que o modelo por resposta (US$ 0,0006 contra US$ 0,000014).

Os testes estão na seção Stretch de `saidas.md`, e os tradeoffs, em `docs/partes/stretch.md`.

## Custo estimado

**US$ 0,71 por mês**, pelo AWS Pricing Calculator, sem descontos nem nível gratuito. O limite do desafio é de US$ 5.

Premissas: 1.000 perguntas, 4 recargas do corpus e 100 consultas no Athena por mês.

| Serviço | Custo mensal (US$) |
|---|---|
| Bedrock, guardrail | 0,600 |
| Lambda | 0,051 |
| S3 | 0,029 |
| Bedrock, Nova Lite | 0,019 |
| Athena | 0,005 |
| CloudWatch | 0,005 |

Sem uso, o ambiente custa cerca de US$ 0,002 por mês, do armazenamento. O detalhe de cada linha está na seção 5.1 de `saidas.md`.

## Como usei IA

Usei o Claude Code em todas as Partes, para comparar arquiteturas, escrever código, Terraform, SQL e documentação, e preparar os comandos. As decisões foram minhas. Parte dos comandos na AWS foi rodada pela IA, com a minha autorização.

| Parte | O que pedi | Como validei |
|---|---|---|
| 0. Setup | Política IAM mínima, Terraform e teste de acesso negado | IAM Access Analyzer, `terraform plan` antes do `apply` e chamadas reais negadas |
| 1. Ingestão | Função de ingestão idempotente e evento do S3 | Etag dos 13 registros comparado com o MD5 local, e reenvio do mesmo arquivo |
| 2. Catálogo | Transformação para Parquet, catálogo e consultas | Resultado comparado com o esperado, calculado dos insumos, e reexecução sem mudança |
| 3. Qualidade | Verificações e reconciliação em SQL | Falha provocada com um campo vazio, e consultas antes, durante e depois |
| 4. Assistente | Função com Bedrock e comparação entre as versões | `comparar.py` nas 10 perguntas, e fidelidade julgada por mim |
| 5. Custo | Premissas da estimativa, localização dos logs e textos | Preenchi a calculadora, e a soma do arquivo foi conferida. A conferência achou uma quantidade de tokens errada, que corrigi |
| Stretch | Guardrail e perguntas de teste | Sete rodadas de teste e repetição das 10 perguntas |

**Sugestão aceita:** o marcador `SEM_RESPOSTA`, que o modelo escreve quando o trecho não responde à pergunta. Os testes mostraram trechos com score bom que não respondiam, e o marcador reduz esse problema sem alterar `buscar()`.

**Sugestões rejeitadas:**
- **Assistente em um script local, com role própria:** o objetivo do projeto é rodar tudo na nuvem, então não fazia sentido deixar o assistente no computador. Ele roda em uma Lambda.
- **Ler os documentos de `raw/`:** em `trusted/`, o dado já passou por verificações e está separado entre vigente e revogado.
- **Números fixos nas consultas de qualidade:** a verificação falharia quando um documento novo chegasse. O esperado passou a ser calculado de `raw/`.

As demais sugestões, com o motivo de cada decisão, estão na seção "Uso de IA" de cada documento em `docs/partes/`.

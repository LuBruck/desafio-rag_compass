# Desafio 1: do dado ao assistente na nuvem

**Fellowship AWS AI FDE Foundations · Turma SEP26**
Data & AI Innovation Studio · AI/R Company

> Transcrição de `[AIR] [01 Fellowship] Desafio-Desafio1Sprints1e2Semanas4e5-SEP26Fase2-Fellows - v4 - 19-11-2026.pdf` ([APROVADO] v4.0 · 19/11/2026 · Vinícius Borges Fortes).

## Fase 2 · Sprints 1 e 2 · Semanas 4 e 5 · Desafio 1

| Item | Informação |
|---|---|
| Fase | Fase 2 (Estágio Formativo) |
| Sprints | Sprint 1 (Cloud AWS e Amazon Bedrock) e Sprint 2 (Data Lake e ETL serverless) |
| Semanas | Semana 4 (apresentação do desafio) e Semana 5 (entrega) |
| Prazo | Prazo único para toda a turma: 23/12/2026, até 23h59. |
| Tempo estimado | Cerca de 20 horas |
| Trilhas Udemy | Sprint 1: https://aircompany.udemy.com/learning-paths/12680457/ · Sprint 2: https://aircompany.udemy.com/learning-paths/12681323/ |
| Entrega | Individual. Um único envio no AI/R Learning, com o link do Pull Request. |
| Nota | Rubrica de 6 dimensões, de 1 a 5. Nota final de 0 a 100. Mínimo de 80. |

---

## 1. Antes de começar

Este desafio continua o trabalho do Bootcamp e das Sprints 1 e 2. Você não começa do zero.

### Pré-requisitos

- Acesso à conta da AWS indicada para você, descrita na seção Onde desenvolver.
- Um repositório Git próprio, com uma branch (ramo) para o desafio.
- O seu assistente de perguntas e respostas do Desafio Bootcamp funcionando no seu computador, com as funções `buscar()` e `responder()`.

### Insumos

- O pacote `insumos_Desafio_Bootcamp_SEP26.zip`, o mesmo do Desafio Bootcamp. Ele traz o corpus (conjunto de documentos) da empresa fictícia Horizonte Tech: 12 arquivos em Markdown, sendo 11 políticas internas e 1 documento de perguntas frequentes.
- O arquivo `metadados.csv`, com uma linha por documento e as colunas `doc_id`, `titulo`, `area_responsavel`, `vigencia_inicio`, `versao`, `status` e `arquivo`.
- O arquivo `perguntas_gabarito.csv`, com as 10 perguntas do Desafio Bootcamp.
- O que você produziu nos workshops das Sprints 1 e 2, como o bucket, a política IAM, a função Lambda, as tabelas e as consultas. Você pode reaproveitar esse material como ponto de partida de cada Parte.

### Tempo estimado

Cerca de 20 horas de trabalho.

**Leia o documento inteiro antes de criar qualquer recurso na AWS. As Partes têm ordem. Cada Parte pede uma evidência em texto.**

### Acessibilidade neste desafio

- Toda evidência é entregue em texto. Não é necessário enviar imagem, captura de tela, áudio ou vídeo.
- Nenhuma instrução depende de cor. Quando uma tela da AWS usar cor para indicar estado, registre o estado por escrito.
- Cada termo técnico em inglês é explicado no Glossário rápido.
- Se você precisa de um formato alternativo ou de outro recurso de acessibilidade, fale com o Scrum Master (SM) da sua turma.

---

## 2. Glossário rápido

| Termo | Explicação |
|---|---|
| Bucket | Recipiente do Amazon S3 que guarda arquivos. Cada arquivo guardado é chamado de objeto. |
| IAM | Identity and Access Management. Serviço da AWS que define quem pode fazer o quê. |
| Role | Papel do IAM. Identidade com permissões que um serviço, como o Lambda, assume para executar. |
| Least privilege | Menor privilégio. Conceder somente as ações e os recursos necessários para a tarefa. |
| Lambda | Serviço da AWS que executa uma função em resposta a um evento, sem servidor para administrar. |
| Data Lake | Repositório de dados em arquivos, organizado em zonas. Neste desafio: raw (dado original), trusted (dado validado) e refined (dado pronto para consumo). |
| Crawler | Recurso do AWS Glue que examina arquivos, identifica colunas e tipos e registra a tabela no catálogo. |
| Data Catalog | Catálogo do AWS Glue. Guarda a descrição das tabelas. Os dados continuam no S3. |
| Athena | Serviço da AWS que executa consultas SQL sobre arquivos do S3. O custo depende dos dados varridos (lidos) pela consulta. |
| Parquet | Formato de arquivo colunar. Permite ler somente as colunas usadas na consulta. |
| Partição | Divisão dos arquivos de uma tabela pelo valor de uma coluna, por exemplo o mês. |
| Idempotência | Propriedade de um processo que pode ser repetido sem duplicar nem corromper o resultado. |
| Reconciliação | Conferência entre origem e destino. Aqui: comparar a zona raw com a zona trusted. |
| Amazon Bedrock | Serviço da AWS que dá acesso, por API, a modelos de linguagem. |
| Chunk | Trecho de um documento. No Desafio Bootcamp, cada seção de uma política é um chunk. |
| Threshold | Limiar. Valor mínimo de score (pontuação) abaixo do qual o assistente responde que não encontrou a informação. |
| Token | Unidade de texto que o modelo lê e gera. O custo da chamada depende dos tokens de entrada e de saída. |
| Guardrail | Conjunto de regras do Amazon Bedrock que avalia a pergunta e a resposta e pode bloquear conteúdo. |
| Pull Request (PR) | Pedido de revisão e incorporação de código em um repositório. |

---

## 3. Contexto

A Horizonte Tech é a empresa fictícia do Desafio Bootcamp. Hoje, os dados das políticas e o assistente funcionam somente no seu computador. A empresa precisa que eles rodem na nuvem, com custo conhecido e com dados catalogados.

Sua tarefa é levar esses dados e o assistente para a AWS. Ao final, você terá um pipeline (sequência de etapas de processamento) de dados sem servidor e o assistente gerando respostas com um modelo do Amazon Bedrock, sempre com a fonte citada.

**Aviso de conteúdo sintético.** A empresa, as políticas e os dados são fictícios e foram criados para este programa. Não use dados reais de pessoas nem de empresas.

---

## 4. Onde desenvolver

- **Conta da AWS:** a conta indicada para você pelo programa, vinculada à conta-matriz da turma. Use somente essa conta.
- **Região, modelos do Amazon Bedrock e serviços liberados:** siga as regras e as políticas pré-configuradas no console, na conta-matriz à qual a sua conta está vinculada. Use somente o que estiver liberado.
- **Limite de gasto:** 5 dólares por Fellow, por mês. Acompanhe o seu gasto no console desde o primeiro dia.
- O crawler do AWS Glue é cobrado a cada execução, mesmo quando termina em segundos. Execute o crawler só quando a estrutura dos dados mudar.
- **Repositório:** use um repositório Git próprio, com uma branch para o desafio e um Pull Request.
- **Código:** Python, como no Bootcamp.
- Não coloque chave de acesso, senha ou token no código nem no repositório.
- Não use conta pessoal com cartão de crédito para este desafio.
- Se o seu acesso falhar, avise o Scrum Master no mesmo dia. Registre a mensagem de erro em texto.

### Modelo de saída acessível

O assistente usa o mesmo modelo de saída acessível do Desafio Bootcamp: texto puro, com exatamente cinco campos, nesta ordem e com estes rótulos em maiúsculas: `PERGUNTA`, `RESPOSTA`, `FONTE`, `SCORE` e `STATUS`.

- `FONTE` traz o identificador do documento, o título e a seção de origem, como no Desafio Bootcamp. Quando não há resposta, o valor é `nenhuma`.
- `SCORE` é o score de similaridade do trecho recuperado.
- `STATUS` aceita apenas os valores `encontrado` e `nao_encontrado`.
- Não use cores, emojis ou símbolos gráficos para indicar sucesso ou falha.

Na versão gerada, só o campo `RESPOSTA` muda: ele passa a trazer o texto escrito pelo modelo. `FONTE` e `SCORE` continuam vindo da função `buscar()`, e não do texto gerado.

Uma pergunta sem resposta no corpus continua com `STATUS` `nao_encontrado` e com a mensagem padrão. O assistente não deve inventar uma resposta.

---

## 5. Atividades

### Parte 0: setup

Prepare o ambiente com menor privilégio.

- Confirme o seu acesso à conta da AWS.
- Crie um bucket com três prefixos, um para cada zona: `raw`, `trusted` e `refined`.
- Crie uma política IAM mínima para o papel que a função Lambda vai usar. Liste cada permissão e explique por que ela é necessária.
- Faça um teste de acesso negado: tente, com o mesmo papel, uma ação fora da política e registre o resultado.

**Evidência em `saidas.md`:** nome do bucket e dos prefixos, texto da política, justificativa de cada permissão e resultado do teste de acesso negado.

### Parte 1: ingestão por evento

Faça a carga acontecer por evento, e não de forma manual.

- Configure um evento do S3 que dispara uma função Lambda quando um arquivo chega à zona `raw`.
- A função deve registrar os metadados do arquivo recebido, por exemplo nome, tamanho e data e hora, com log (registro de execução) no CloudWatch.
- Envie `metadados.csv` e os 12 documentos do corpus para a zona `raw` e confirme o registro de cada arquivo.
- Envie o mesmo arquivo uma segunda vez e mostre que o reprocessamento não duplica o resultado.

**Evidência em `saidas.md`:** configuração do evento, trecho do log da execução e resultado do reprocessamento.

### Parte 2: catálogo e consultas

Torne os dados consultáveis.

- Monte a tabela `documentos` a partir de `metadados.csv`, com as mesmas 7 colunas.
- Monte a tabela `chunks` a partir dos documentos da zona `raw`: uma linha por seção de documento, com as colunas `doc_id`, `secao`, `texto` e `status`. O `status` vem de `metadados.csv`.
- Grave as duas tabelas na zona `trusted` em formato Parquet. Particione a tabela `chunks` pela coluna `status`.
- Registre as tabelas no Glue Data Catalog. Você pode usar um crawler.
- Escreva e execute 3 consultas no Athena. Ao menos uma deve juntar as duas tabelas.
- Execute uma mesma consulta com e sem o filtro de partição. Registre os dados varridos em cada caso e justifique a coluna de partição pelo padrão de consulta.

**Evidência em `saidas.md`:** nomes das tabelas e esquema, texto das 3 consultas com o resultado e os dados varridos medidos.

### Parte 3: qualidade e reconciliação

Prove que o dado da zona `trusted` é confiável.

- Aplique quatro verificações de qualidade: contagem de registros, valores nulos, duplicidade e schema (colunas e tipos).
- Faça a reconciliação entre a zona `raw` e a zona `trusted`. A origem tem 12 documentos e 46 seções. Explique cada diferença de contagem.
- Se uma verificação falhar, registre a falha e o tratamento aplicado.

**Evidência em `saidas.md`:** resultado de cada verificação e tabela de reconciliação `raw` x `trusted`.

### Parte 4: assistente no Bedrock

Migre o assistente do Desafio Bootcamp para resposta gerada.

- Faça o assistente ler o corpus e o `metadados.csv` do bucket, e não do seu computador.
- Altere a função `responder()` para gerar a resposta com um modelo do Amazon Bedrock liberado na sua conta, a partir do chunk (trecho) recuperado.
- **Não altere a função `buscar()`.** A regra de vigência continua valendo: o documento revogado POL-004 fica fora do ranqueamento.
- Mantenha o threshold (limiar de score). Abaixo dele, o assistente não chama o modelo e devolve `STATUS` `nao_encontrado`.
- Mantenha o modelo de saída acessível, com os cinco campos.
- Rode as 10 perguntas de `perguntas_gabarito.csv` nas duas versões: extrativa e gerada.
- Monte uma tabela comparativa por pergunta. Registre a fidelidade ao documento. Para o nível mais alto da rubrica, registre também custo e latência (tempo de resposta).
- Confirme que a pergunta P10, que não tem resposta no corpus, continua com `STATUS` `nao_encontrado` na versão gerada.

**Evidência em `saidas.md`:** saída das 10 perguntas nas duas versões e tabela comparativa.

### Parte 5: custo e operação

Mostre que o custo é conhecido e que o ambiente está sob controle.

- Faça a estimativa de custo mensal no AWS Pricing Calculator. Registre as premissas de uso que você adotou.
- Indique onde ficam os logs de cada componente.
- Ao terminar, remova os recursos que não precisam continuar ativos e registre o que foi removido.

**Evidência em `saidas.md`:** premissas e valor da estimativa, localização dos logs e lista de recursos removidos.

### Stretch (opcional)

Configure um guardrail no Amazon Bedrock e teste com 3 perguntas fora do escopo das políticas internas. Registre cada pergunta, o resultado e o ajuste feito. O Stretch recebe nota de 0 a 5 e não entra na média.

---

## 6. O que entregar

Faça um único envio no AI/R Learning com o link do Pull Request. O repositório deve conter:

1. `README.md` com as decisões tomadas, o custo estimado e a seção **Como usei IA**.
2. `saidas.md` com a evidência em texto de cada Parte, na ordem das Partes.
3. `reflexao.md` com a reflexão por escrito.
4. Código, política IAM e consultas SQL.

### Estrutura sugerida do repositório

- `README.md`
- `saidas.md`
- `reflexao.md`
- `infra/` (política IAM e configurações)
- `src/` (função Lambda e script do assistente)
- `sql/` (consultas do Athena)

### Como usei IA

Descreva o que você pediu à ferramenta de IA em cada Parte e como validou o resultado. Registre ao menos uma sugestão da IA que você aceitou e ao menos uma que você rejeitou, com o motivo.

---

## 7. Reflexão por escrito

Responda em texto corrido, em `reflexao.md`:

1. Qual decisão técnica você mudaria se fizesse o desafio de novo? Por quê?
2. Em qual pergunta de `perguntas_gabarito.csv` a resposta gerada foi pior que a extrativa? O que explica a diferença?
3. Qual permissão você removeu ou reduziu durante o desafio? O que mudou?

---

## 8. Regras

- A entrega é individual.
- O prazo é único para toda a turma. Desafio não entregue recebe nota 0.
- A reentrega é voluntária e não altera a nota. A devolutiva é enviada em até 7 dias corridos.
- Use somente dados sintéticos. Não use dados reais de pessoas nem de empresas.
- Use somente as ferramentas de IA liberadas para a turma. Todo uso de IA deve ser registrado na seção **Como usei IA**.
- O assistente responde somente pelo corpus e pelos documentos vigentes. Pergunta sem resposta no corpus recebe `STATUS` `nao_encontrado`.

---

## 9. Resumo da rubrica

Cada dimensão recebe nota de 1 a 5. Os níveis 2 e 4 são intermediários. A nota final é a média das 6 dimensões multiplicada por 20, em escala de 0 a 100. O mínimo é 80, que corresponde à média 4,0.

| Dimensão | 1 (insuficiente) | 3 (adequado) | 5 (exemplar) |
|---|---|---|---|
| 1. Ambiente e segurança | Recursos criados sem política IAM ou com permissão total. | Bucket em zonas e política IAM mínima documentada. | Além do 3: justificativa de cada permissão e evidência de teste de acesso negado. |
| 2. Ingestão por evento | Carga manual ou sem registro. | Evento S3 dispara Lambda que registra metadados. | Além do 3: reprocessamento idempotente demonstrado. |
| 3. Catálogo e consulta | Tabelas não catalogadas ou consultas falham. | Tabelas no Glue e 3 consultas Athena corretas. | Além do 3: particionamento justificado por dados varridos medidos. |
| 4. Qualidade e reconciliação | Sem verificação de qualidade. | Quatro verificações e reconciliação raw x trusted. | Além do 3: falha de qualidade detectada e tratada com registro. |
| 5. Assistente no Bedrock | Saída fora do modelo acessível ou sem FONTE. | Geração via Bedrock com FONTE e STATUS; pergunta sem resposta tratada como não encontrada. | Além do 3: comparação extrativo x gerado com custo e latência. |
| 6. Documentação, custo e uso de IA | README ausente ou sem Como usei IA. | README com decisões, custo estimado e Como usei IA. | Além do 3: trade-offs (escolhas com perdas e ganhos) explícitos e rejeição de sugestão da IA justificada. |

**Stretch:** nota de 0 a 5, registrada à parte. Não entra na média.

---

## 10. Onde está a maior dificuldade

- **Menor privilégio.** O caminho mais rápido é conceder permissão ampla. A rubrica pede o contrário: permissão mínima, justificada e testada.
- **Idempotência.** Enviar o mesmo arquivo duas vezes não pode duplicar o resultado. Pense nisso antes de escrever a função.
- **Reconciliação.** Uma diferença de contagem entre raw e trusted precisa de explicação escrita, e não apenas de um número.
- **Fidelidade da resposta gerada.** O modelo pode escrever uma frase plausível que o documento não sustenta. Compare cada resposta com o trecho da fonte.
- **Custo.** Recursos esquecidos continuam gerando custo. Registre o que você criou e o que removeu.

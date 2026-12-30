# Melhorias possíveis do sistema

Situação em 29/12/2026: **nenhuma melhoria deste documento está implementada.** São planos possíveis, para fazer somente se sobrar tempo depois das Partes 3, 4 e 5. O básico do desafio não depende de nenhum deles.

Isso vale também para a última seção, "Teste ampliado do fluxo completo".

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
| A decidir | Índice TF-IDF pronto em `refined/` | O assistente não monta o índice a cada pergunta, e a zona `refined` passa a ter uso | Mais uma Lambda, uma role e um arquivo que pode ficar desatualizado |

O índice em `refined/` não entrou na ordem: a decisão foi adiada em 29/12/2026. A medição na AWS mostrou 4 ms para montar o índice, de 459 ms no total da versão gerada (medianas). Depois que o assistente passou a ler só os vigentes, foram 5 ms de 440 ms.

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
Há dois tipos em avaliação. Eles resolvem problemas diferentes e podem ser usados juntos.

| Tipo | O que segura | Quando o documento sai |
|---|---|---|
| A. Por defeito | Documento com problema, como um campo vazio | Alguém corrige e reenvia |
| B. Por espera | Documento sem metadados, ou metadados sem documento | A parte que falta chega em `raw/` |

#### Tipo A: por defeito
O documento com problema fica fora de `trusted/`, os demais são processados e o motivo vai para um relatório reescrito a cada execução. O original continua em `raw/`.
- Se o assistente ler de `raw/`, a quarentena não o protege.
- Um documento já publicado que passe a ter defeito sumiria das tabelas.

#### Tipo B: por espera
Ideia registrada em 29/12/2026 e adiada. Ainda não foi confirmada com o supervisor.

**Fluxo original da ideia:**
1. Uma POL chega em `raw/`.
2. A Lambda verifica se ela está em `metadados.csv`.
3. Se não estiver, a POL vai para `quarentena/`.
4. Quando um `metadados.csv` chega em `raw/`, a Lambda verifica se alguma POL dele está em `quarentena/`.
5. Se estiver, a POL e os metadados vão para `trusted/`. Se não, vão somente os metadados.

**Fluxo ajustado:**
1. Qualquer arquivo chega em `raw/`.
2. A Lambda compara os documentos com as linhas de `metadados.csv`.
3. Quem tem documento e metadados vai para `trusted/`.
4. Quem tem só um dos dois fica como pendente em um relatório.

**Motivo dos ajustes:**
- A POL que já está no CSV segue direto. Esse caminho faltava no fluxo original.
- Metadados sem documento não são publicados: `documentos` teria uma linha sem nenhuma seção em `chunks`.
- O original não sai de `raw/`. O relatório basta para registrar a pendência, sem a pasta `quarentena/`.

**Efeito no gatilho:** a ordem de envio deixa de importar, e qualquer arquivo em `raw/` poderia disparar a transformação, sem reenviar o CSV (melhoria 2). Cuidados:
- Na carga completa, ela rodaria várias vezes, e as tabelas poderiam ficar incompletas por um tempo.
- É preciso limitar a Lambda a uma execução por vez, para uma execução antiga não sobrescrever a mais nova.
- Este tipo não detecta defeitos. Para isso, continua valendo o bloqueio atual ou o tipo A.

### 4. DynamoDB
Substituiria os arquivos JSON de `controle/ingestao/` por uma tabela com um item por conteúdo recebido. A gravação condicional manteria a proteção contra duplicação. A role trocaria `s3:PutObject` por `dynamodb:PutItem`, e o teste de acesso negado precisaria ser revisto.

### 5. SQS
O supervisor recomendou deixar de fora por enquanto: não há ganho para este volume.

### Índice TF-IDF pronto em `refined/`
Proposta do usuário em 29/12/2026, com intenção de implementar.

**Fluxo:**
1. A transformação grava `documentos` e `chunks` em `trusted/`.
2. Uma Lambda nova lê `documentos` e a partição vigente de `chunks`, monta os chunks com título e o índice TF-IDF, e grava tudo em um só arquivo em `refined/`.
3. O assistente lê esse arquivo, em vez de ler as tabelas e montar o índice.

**O que a medição local mostrou (29/12/2026, sem o tempo do S3, quando o assistente ainda lia três arquivos):**

| Etapa | Tempo |
|---|---|
| Ler os três Parquet | 5,9 ms |
| Montar o índice | 3,9 ms |
| Carregar o índice pronto | 0,2 ms |

O ganho local é de cerca de 10 ms por pergunta, além de uma leitura a menos no S3. A chamada de teste ao modelo levou 341 ms. A primeira execução não deve ficar mais rápida, porque `buscar()` continua precisando do scikit-learn.

**Como decidir:** comparar, na Lambda, `latencia_leitura_ms` e `latencia_indice_ms` com `latencia_total_ms`. Mesmo com ganho pequeno, a proposta pode valer por dar uso à zona `refined` e deixar o assistente só com a consulta.

**Cuidados:**
- O índice precisa ser refeito a cada transformação. Se não for, uma política revogada continua nas respostas.
- O formato mais simples é o `pickle`, que executa código ao ser aberto. Só a Lambda do índice pode gravar nesse caminho.
- As duas funções precisam da mesma versão do scikit-learn. Usar o mesmo pacote `.zip`, com outro ponto de entrada, resolve isso.
- A role do assistente trocaria a leitura de `trusted/` pela leitura de um arquivo de `refined/`.

### Modelo como juiz da fidelidade (LLM-as-a-judge)
Um segundo modelo classificaria cada resposta como fiel, parcial ou infiel. Na Parte 4, o julgamento foi humano (D6), porque eram poucas respostas e o juiz também erra e tem custo. Passaria a valer com centenas de respostas, usando os julgamentos humanos para conferir o juiz.

## Alternativas à quarentena

| Alternativa | Como funciona | Quando usar |
|---|---|---|
| Bloquear a publicação (atual) | Qualquer erro para tudo, e a última versão boa continua valendo | Poucos documentos, que precisam estar completos |
| Publicar com aviso | Grava tudo e registra o problema | Problemas leves, como um título fora do padrão |
| Validar antes do envio | Um script confere os arquivos antes de irem para `raw/` | Quando uma só pessoa envia os arquivos. Não substitui a validação na nuvem |
| Quarentena | Isola o documento com problema e segue com os demais | Muitos documentos, em que um erro não pode travar o resto |

Para o básico, a escolha é bloquear a publicação. A Parte 3 demonstrou esse tratamento com um campo vazio no CSV (`docs/partes/parte-3.md`, D4 e D5).

## Teste ampliado do fluxo completo

Decidido em 29/12/2026: ao testar o fluxo inteiro, provocar também uma falha para cada verificação da Parte 3. Até aqui, só a de nulos foi vista falhando.

Atualização de 30/12/2026: o teste é opcional e não foi feito. O teste que o usuário considerava necessário era o da Parte 3, com um campo vazio no CSV (`saidas.md`, seções 3.4 a 3.6).

- [ ] **Contagem e reconciliação** (`sql/07`, `sql/11` e `sql/12`): enviar a `raw/` a POL-006 com uma seção a mais e consultar antes de rodar a transformação. `raw` fica com 47 seções e `trusted` com 46.
- [ ] **Duplicidade** (`sql/09`): a transformação agora recusa seção repetida. Mostrar o bloqueio na AWS. Para ver a consulta falhar, o dado repetido precisa ser gravado direto em `trusted/`.
- [ ] **Schema** (`sql/10`): mudar o tipo de `versao` só no catálogo, consultar e desfazer.
- [ ] **Restauração:** reenviar os originais, rodar a transformação e conferir as 47 linhas com `passou`.

# Parte 1: ingestão por evento

Situação: concluída em 27/12/2026. A entrega usa o evento direto, e o EventBridge ficou como melhoria futura (D1).

## Objetivo e rubrica

Registrar cada arquivo que chega à zona `raw` por evento, sem carga manual do registro, com log no CloudWatch e sem duplicar o resultado no reenvio.

Dimensão 2 da rubrica (Ingestão por evento). O nível 3 exige que o evento do S3 dispare a Lambda que registra metadados. O nível 5 exige também o reprocessamento idempotente demonstrado.

## Arquitetura

1. O usuário envia `metadados.csv` e os 12 documentos para `raw/`.
2. O S3 emite um evento `s3:ObjectCreated:*`, filtrado pelo prefixo `raw/`, e invoca a função `horizonte-ingestao` de forma assíncrona.
3. A função extrai do evento a chave, o tamanho, a data e hora e o etag, sem ler o arquivo.
4. A função grava `controle/ingestao/<caminho dentro de raw>/<etag>.json`, com a condição "somente se não existir".
5. A função escreve uma linha em JSON no CloudWatch Logs, com os metadados e a situação: `registrado` ou `ja_processado`.

Entradas: 13 arquivos em `raw/`. Saídas: 13 registros em `controle/ingestao/` e uma linha de log por evento recebido.

## Decisões e tradeoffs

### D1: evento do S3 direto para a Lambda
- **Escolha:** notificação do bucket que invoca a função, sem serviço intermediário.
- **Alternativas:** S3 → SQS → Lambda; S3 → EventBridge → Lambda.
- **O que ganho:** é o desenho descrito no enunciado, com menos recursos para criar, explicar e remover. A role da função não muda.
- **O que perco:** se a função falhar na primeira execução e nas duas novas tentativas, o evento é descartado. Não há fila de falhas nem alarme: a perda só aparece no log ou na contagem de registros. O tratamento é reenviar o arquivo.
- **Quando eu mudaria:** com volume maior ou sem alguém conferindo a contagem, a SQS com fila de falhas compensaria. Com vários consumidores do mesmo evento, o EventBridge compensaria.
- **Adendo, em aberto (27/12/2026):** o usuário prefere S3 → EventBridge → Lambda, para facilitar mudanças de regra, destino ou filtro, e aguarda um aval para trocar. Sem o aval, vale o evento direto. A troca mudaria o gatilho no Terraform, a permissão de invocação e a leitura do evento em `registro.py`. A gravação do registro e a role da função continuariam iguais.
- **Decisão final (30/12/2026):** a entrega usa o evento direto. O supervisor aprovou o EventBridge, mas a troca ficou como melhoria futura (`docs/melhorias-futuras.md`).

### D2: `raw/` repete a estrutura dos insumos
- **Escolha:** `raw/metadados.csv` e `raw/corpus/*.md`.
- **Alternativas:** tudo direto em `raw/`; uma pasta também para o CSV.
- **O que ganho:** os documentos ficam separados do CSV, e o assistente da Parte 4 mantém os mesmos caminhos relativos.
- **O que perco:** o registro de controle precisa considerar o caminho, e não só o nome do arquivo (D3).
- **Quando eu mudaria:** se o Glue passasse a ler o CSV direto de `raw/`, ele precisaria de uma pasta própria. O plano é catalogar somente a zona `trusted`.

### D3: chave do registro com o caminho completo e o etag
- **Escolha:** `controle/ingestao/<caminho dentro de raw>/<etag>.json`. Exemplo: `controle/ingestao/corpus/POL-002_ferias.md/<etag>.json`.
- **Alternativas:** somente o nome do arquivo e o etag, como planejado na D2 da Parte 0.
- **O que ganho:** arquivos iguais em pastas diferentes geram registros diferentes. Só com o nome, o segundo seria ignorado.
- **O que perco:** chaves mais longas. Continua valendo a limitação já aceita na Parte 0: se um arquivo mudar e voltar ao conteúdo antigo, a volta aparece como `ja_processado`. Além disso, o mesmo arquivo enviado em partes (multipart) pode ter outro etag e gerar um segundo registro. Os 13 arquivos não são afetados.
- **Quando eu mudaria:** se fosse preciso guardar o histórico de todos os envios, e não de cada conteúdo distinto.

### D4: idempotência com escrita condicional
- **Escolha:** gravar com `If-None-Match: *`. Se o registro já existe, o S3 responde 412, e a função trata isso como sucesso, com a situação `ja_processado`.
- **Alternativas:** consultar antes de gravar; sobrescrever o registro; DynamoDB com escrita condicional.
- **O que ganho:** a verificação e a gravação são uma única operação, então dois eventos simultâneos não duplicam o registro. O S3 pode entregar o mesmo evento mais de uma vez, e esse caso também fica coberto. Basta `s3:PutObject`, que a role já tem.
- **O que perco:** a tentativa recusada também conta como requisição ao S3. Há um objeto de controle para cada arquivo, o que dobra a quantidade de objetos e dificulta ver todos os registros juntos.
- **Por que não DynamoDB:** em um projeto maior, seria a escolha mais adequada, com um item por arquivo, consulta fácil e atualização de estado. Aqui, são 13 arquivos, e ele adicionaria um serviço e uma permissão sem melhorar o resultado.
- **Quando eu mudaria:** se o registro precisasse ser atualizado depois de criado, ou se o volume exigisse consultar os registros em conjunto. Nesses casos, eu usaria o DynamoDB.

### D5: outros erros fazem a função falhar
- **Escolha:** somente o 412 é tratado. Qualquer outro erro, inclusive o 409 de conflito, encerra a execução com falha.
- **Alternativas:** registrar o erro no log e terminar com sucesso.
- **O que ganho:** a Lambda tenta de novo até duas vezes, e o log mostra o arquivo afetado, com a situação `falhou`.
- **O que perco:** um erro permanente gera três execuções com falha.
- **Quando eu mudaria:** se houvesse uma fila de falhas para receber esses eventos.

### D6: lógica separada da integração
- **Escolha:** `registro.py` interpreta o evento e monta a chave e o conteúdo, sem importar SDK. `handler.py` chama o S3 e escreve o log.
- **Alternativas:** um arquivo único, como no teste da Parte 0.
- **O que ganho:** a lógica pode ser verificada sem simular a AWS, e uma troca de gatilho (D1) fica restrita a `registro.py`.
- **O que perco:** o pacote da função passa a ter dois arquivos.
- **Quando eu mudaria:** não há motivo previsto.

## Regras desta Parte
- A função só grava em `controle/`. O evento só observa `raw/`. As duas condições juntas evitam que a função dispare a si mesma.
- A chave do objeto vem codificada no evento e precisa ser decodificada antes do uso.
- O registro é gravado antes da linha de log. Assim, o log nunca afirma um registro que não existe.
- O marcador vazio `raw/` precisa existir antes do evento. Pastas não devem ser criadas pelo console, porque o marcador criado dispararia a função e entraria na contagem.
- `perguntas_gabarito.csv` não é enviado: o enunciado pede somente `metadados.csv` e os 12 documentos.
- O reenvio usa `aws s3 cp`. O `aws s3 sync` ignora arquivos iguais e não geraria evento.
- O código do teste de acesso negado continua no repositório, mas deixa de ser o código publicado.
- Os arquivos em `raw/` ficam no bucket ao final: são a origem das Partes 2 a 4.

## Recursos, permissões e custo

| Recurso | Para que serve | Permissão necessária | Custo esperado | Como remover |
|---|---|---|---|---|
| Notificação do bucket, prefixo `raw/` | Disparar a função a cada arquivo | Usuário: configurar a notificação do bucket | Sem custo próprio | `terraform destroy` |
| Permissão de invocação na função | Autorizar o S3 a invocar a função, somente a partir deste bucket e desta conta | Usuário: alterar a política da função | Sem custo | `terraform destroy` |
| Função `horizonte-ingestao` (código novo) | Registrar os metadados | Role da função: sem mudança | Dentro do nível gratuito | `terraform destroy` |
| 13 arquivos em `raw/` e 13 registros em `controle/ingestao/` | Dado original e controle | Usuário: gravar em `raw/`. Função: `s3:PutObject` em `controle/ingestao/*` | Cerca de 28 gravações, US$ 0,00014 | `terraform destroy`, que apaga o conteúdo do bucket |

A política da role continua a da Parte 0, sem nenhuma ação nova. O teste de acesso negado continua válido.

Fontes consultadas em 27/12/2026, na documentação da AWS: escrita condicional do S3, estrutura e entrega das notificações do S3 e novas tentativas da invocação assíncrona do Lambda. O preço por gravação é o consultado na Parte 0.

## Mudanças em relação ao plano
- 27/12/2026, no desenho: a chave do registro passou a incluir o caminho dentro de `raw/`, e não só o nome do arquivo (D3). Isso ajusta a D2 da Parte 0. Nenhum registro havia sido gravado no formato anterior.
- 27/12/2026, na execução: a regra do projeto é que o usuário rode os comandos na AWS. O usuário rodou os dois primeiros blocos (conferência inicial, `plan` e `apply`) e autorizou a IA a rodar os envios e as conferências, com descrição e custo informados antes de cada bloco. A mudança vale para esta Parte.
- 27/12/2026, na execução: as esperas fixas antes de ler o log foram trocadas por checagem repetida, a partir do envio dos 12 documentos.
- 27/12/2026, depois da revisão: o log de falha passou a trazer o arquivo afetado, com a situação `falhou` (D5), e a função passou a recusar chaves fora de `raw/`. A função foi publicada de novo, e o reenvio foi repetido com a versão final. Os dois casos de falha foram verificados só com o S3 simulado.

## Uso de IA

Ferramenta: Claude Code. Foi usada para comparar arquiteturas, escrever o código da função, a verificação e o Terraform, e rodar os envios e as conferências na AWS.

| Sugestão da IA | Decisão | Motivo do usuário |
|---|---|---|
| Evento do S3 direto para a Lambda (D1) | Aceita por enquanto, com possível troca para EventBridge | É o que o documento do desafio pede. Se pudesse escolher, usaria o EventBridge como intermediário, para facilitar mudanças de regra, destino ou filtro |
| Documentos em `raw/corpus/` e CSV na raiz de `raw/` (D2) | Aceita | Fica igual ao projeto anterior, em locais já conhecidos e fáceis de observar e editar |
| Caminho completo na chave do registro (D3) | Aceita | Arquivos com o mesmo nome em caminhos diferentes não interferem um no registro do outro |

Como o resultado foi validado: oito cenários com `assert` e S3 simulado (`src/lambda_ingestao/verificar_ingestao.py`); `terraform plan` conferido antes do `apply`; etag dos 13 registros comparado com o MD5 dos arquivos locais; reenvio real com comparação da lista de registros antes e depois.

## Critério de pronto
- [x] Evidência em `saidas.md` com saída real
- [x] Nível 5 da rubrica conferido
- [x] Decisões e mudanças registradas
- [x] Uso de IA anotado

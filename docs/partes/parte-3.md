# Parte 3: qualidade e reconciliação

Situação: concluída em 29/12/2026.

## Objetivo e rubrica

Provar que o dado da zona `trusted` é confiável: quatro verificações de qualidade (contagem, nulos, duplicidade e schema) e reconciliação entre `raw` e `trusted`, com cada diferença explicada.

Dimensão 4 da rubrica (Qualidade e reconciliação). O nível 3 exige as quatro verificações e a reconciliação. O nível 5 exige também uma falha de qualidade detectada e tratada, com registro.

## Arquitetura

1. As verificações são consultas SQL em `sql/`, executadas no Athena, no workgroup `horizonte-tech`.
2. Uma tabela nova no Glue, `raw_linhas`, lê cada linha dos arquivos de `raw/` como texto. A coluna oculta `"$path"` do Athena informa o arquivo de origem.
3. As quatro verificações devolvem `passou` ou `falhou`. Nulos e duplicidade leem as tabelas da zona `trusted`, a contagem compara essas tabelas com `raw_linhas`, e a de schema lê o catálogo.
4. A reconciliação conta documentos e seções direto em `raw_linhas` e compara com `documentos` e `chunks`.
5. Uma falha provocada mostra o ciclo completo: detecção, tratamento e nova verificação.

Entradas: `raw/metadados.csv`, os 12 documentos de `raw/corpus/` e as tabelas `documentos` e `chunks`. Saídas esperadas: quatro verificações com `passou` e reconciliação com 12 documentos e 46 seções nos dois lados.

### Ciclo da falha

1. As verificações rodam sobre o dado atual e passam.
2. Uma versão defeituosa do CSV, com uma `area_responsavel` vazia, é enviada para `raw/`.
3. A transformação atual aceita o arquivo, e a verificação de nulos detecta a falha em `trusted`.
4. A transformação é corrigida para recusar campo vazio e seção repetida antes de gravar.
5. A execução com o CSV defeituoso passa a ser bloqueada, sem alterar `trusted`.
6. O CSV original é reenviado, a transformação roda e as verificações passam de novo.

## Decisões e tradeoffs

### D1: verificações em SQL no Athena
- **Escolha:** consultas versionadas em `sql/`, executadas por comando.
- **Alternativas:** uma Lambda de qualidade; um script local com boto3.
- **O que ganho:** roda na nuvem, sem função, role ou log group novos. O resultado vem da leitura das tabelas publicadas, e não da memória de quem as gravou.
- **O que perco:** a execução é manual. Nada impede o consumo de um dado ruim entre a gravação e a verificação.
- **Quando eu mudaria:** se a transformação passasse a rodar sozinha, a verificação precisaria rodar junto, em uma Lambda.

### D2: contagem da origem sem `gerar_chunks()`
- **Escolha:** contar em SQL as linhas que começam com `##`, na tabela `raw_linhas`.
- **Alternativas:** contar com `gerar_chunks()`; comparar só com os números fixos do enunciado.
- **O que ganho:** a contagem é independente do código que gerou `trusted`. Um erro no chunking apareceria como diferença.
- **O que perco:** a regra que define uma seção fica escrita em dois lugares, e a comparação é de contagem, não de conteúdo.
- **Quando eu mudaria:** se os documentos tivessem `##` dentro de blocos de código, a contagem por linha deixaria de valer.

### D3: uma só tabela para toda a zona `raw`
- **Escolha:** `raw_linhas`, com uma coluna de texto, sobre todo o prefixo `raw/`.
- **Alternativas:** uma tabela para o CSV e outra para os documentos.
- **O que ganho:** uma tabela a menos. O Athena só aceita pasta como local, e o CSV está na raiz de `raw/`, então uma tabela só para ele também leria os documentos.
- **O que perco:** cada consulta precisa separar os arquivos pelo caminho.
- **Quando eu mudaria:** se fosse preciso consultar as colunas do CSV original, e não só contar as linhas.

### D4: falha provocada com um campo vazio
- **Escolha:** `area_responsavel` vazia em uma linha do CSV.
- **Alternativas:** um defeito que a transformação já bloqueia, como uma seção sem texto.
- **O que ganho:** a lacuna é real. Um teste local mostrou que a transformação atual aceita `area_responsavel` vazia, `titulo` vazio e seção repetida.
- **O que perco:** `trusted` fica com um dado errado durante o teste, e a ingestão guarda um registro do CSV defeituoso. Nada consome `trusted` nesta fase.
- **Quando eu mudaria:** com consumidores ativos, o teste seria feito em um bucket separado.

### D5: tratamento por bloqueio, na transformação
- **Escolha:** recusar campo vazio e seção repetida antes da primeira gravação.
- **Alternativas:** preencher com um valor padrão; publicar com aviso; quarentena (`docs/melhorias-futuras.md`).
- **O que ganho:** a versão publicada não é alterada por uma origem defeituosa, e nenhum valor inventado entra na tabela. Segue o tratamento que a função já usa. No teste desta Parte, a versão publicada antes do bloqueio já contém o defeito, porque a detecção exige isso. Ela volta ao normal no passo 6 do ciclo.
- **O que perco:** um único campo vazio impede a atualização de todos os documentos.
- **Quando eu mudaria:** com muitos documentos, em que um erro não pode travar o resto.

## Regras desta Parte
- A correção da transformação só é publicada depois de a falha ser detectada em `trusted`.
- O CSV defeituoso fica fora do repositório, e `Insumos/` não é alterado.
- Ao final, `raw/metadados.csv` precisa ser igual ao original, com a comparação do etag registrada.
- Cada consulta de `sql/` fica em um arquivo, sem nome de bucket.
- A verificação de schema compara o catálogo com o esperado. Uma coluna extra dentro do Parquet não seria percebida.
- A verificação de nulos não devolve linha para uma tabela vazia, então não acusa `falhou` nesse caso. Quem detecta a tabela vazia é a contagem (`sql/07`).
- Em `sql/12`, a conferência 6 explica a diferença de 3 seções, mas só falha quando a 5 também falha. Uma seção na partição errada é detectada por `sql/07`.

## Recursos, permissões e custo

| Recurso | Para que serve | Permissão necessária | Custo esperado | Como remover |
|---|---|---|---|---|
| Tabela `raw_linhas` no Glue | Ler a origem em SQL | Usuário: criar no Glue | Dentro do primeiro milhão de objetos gratuito | `terraform destroy` |
| Consultas no Athena | Verificações e reconciliação | Usuário: executar consultas, ler `raw/` e `trusted/` e gravar em `athena-resultados/` | US$ 5 por TB, mínimo de 10 MB: cerca de US$ 0,00005 por consulta | Não se aplica |
| Execuções das duas funções | Ciclo da falha | Usuário: enviar a `raw/` e invocar a transformação | Dentro do nível gratuito | Não se aplica |

As roles das funções não mudam.

O preço do Athena foi consultado na Parte 2, em 28/12/2026.

## Mudanças em relação ao plano
- 28/12/2026, no desenho: a regra do projeto é que o usuário rode os comandos na AWS. Nesta Parte, o usuário roda o `plan`, e a IA roda os demais blocos depois do ok, com descrição, custo e modificações informados antes de cada um.
- 29/12/2026, na execução: `sql/07` e `sql/12` tinham os números 12, 46, 43 e 3 fixos e falhariam com um documento novo. O usuário apontou o problema, e o esperado passou a ser calculado de `raw/`. O que se perde: se um documento sumir de `raw/` e do CSV ao mesmo tempo, a contagem continua passando. Os totais do enunciado, 12 e 46, são conferidos na evidência. Os números continuam fixos em `verificar_transformacao.py`, que é um teste local com arquivos conhecidos.
- 29/12/2026, na execução: a IA propôs provocar uma falha para cada verificação. O usuário decidiu manter só a falha de nulos (D4). As outras verificações não foram vistas falhando, e o teste delas ficou para o teste do fluxo completo (`docs/melhorias-futuras.md`).

## Uso de IA

Ferramenta: Claude Code.

| Sugestão da IA | Decisão | Motivo do usuário |
|---|---|---|
| Verificações em SQL no Athena, sem função nova (D1) | Aceita | As verificações servem para conferir se o fluxo está correto. Não é preciso que rodem a cada execução |
| Falha provocada com `area_responsavel` vazia (D4) | Aceita | Testa uma das verificações e mostra que ela funciona de fato |
| Números fixos de contagem em `sql/07` e `sql/12` | Rejeitada: o esperado passou a ser calculado de `raw/` | O usuário apontou que a verificação falharia se os documentos mudassem ou aumentassem |
| Provocar uma falha para cada verificação | Adiada: nesta Parte ficou só a falha de nulos | Praticidade neste momento. As outras falhas entram no teste do fluxo completo, ao final |

Como o resultado foi validado: 21 cenários com `assert` e S3 simulado. Com a transformação anterior, a execução teve 9 `ok` e parou no cenário "data vazia", sem chegar aos 5 cenários novos; com a correção, os 21 passaram. Também foram usados: `terraform plan` conferido antes de cada `apply`; as seis consultas executadas antes, durante e depois da falha; etags de `trusted/` comparados com os da Parte 2.

## Critério de pronto
- [x] Evidência em `saidas.md` com saída real
- [x] Nível 5 da rubrica conferido
- [x] Decisões e mudanças registradas
- [x] Uso de IA anotado

# Parte 4: assistente no Bedrock

Situação: concluída em 29/12/2026.

## Objetivo e rubrica

Rodar o assistente na AWS, com os documentos lidos do bucket e a resposta escrita por um modelo do Amazon Bedrock, sem mudar a busca nem o formato de saída.

Dimensão 5 da rubrica (Assistente no Bedrock). O nível 3 exige geração via Bedrock com `FONTE` e `STATUS`, e pergunta sem resposta tratada como `nao_encontrado`. O nível 5 exige também a comparação entre a versão extrativa e a gerada, com custo e latência.

## Arquitetura

1. O usuário invoca a função `horizonte-assistente` com uma pergunta e a versão desejada: `extrativa` ou `gerada`.
2. A função lê, na zona `trusted`, a tabela `documentos` e a partição vigente de `chunks`, junta o título a cada chunk e monta o índice TF-IDF.
3. `buscar()` devolve o trecho vigente mais similar, com o score.
4. Se o score for menor que 0.33, a função devolve `nao_encontrado` sem chamar o modelo.
5. Na versão gerada, o modelo recebe a pergunta e o trecho. Se o trecho não responder, ele escreve `SEM_RESPOSTA`, e a função devolve `nao_encontrado`.
6. A função devolve o texto com os cinco campos e, separadas dele, as medidas da chamada: tokens e latência. As medidas também vão para o log.

Um script local invoca a função para as 10 perguntas, nas duas versões, e monta a tabela comparativa.

## Decisões e tradeoffs

### D1: assistente em uma Lambda
- **Escolha:** função em `.zip`, com as bibliotecas dentro do pacote, sem as pastas de testes delas. O pacote é enviado pelo S3, em `artefatos/`.
- **Alternativas:** script local com role própria; script local com o perfil de administrador; Lambda com imagem de contêiner.
- **O que ganho:** o assistente roda inteiro na nuvem, com permissões próprias e log no CloudWatch, sem Docker nem repositório de imagens.
- **O que perco:** o pacote montado para teste tem 214 MB, perto do limite de 250 MB, e a primeira execução é lenta, porque carrega o scikit-learn.
- **Quando eu mudaria:** se uma biblioteca nova passasse do limite, a função iria para uma imagem de contêiner.

### D2: Amazon Nova Lite
- **Escolha:** `amazon.nova-lite-v1:0`, informado por uma variável do Terraform que alimenta a função e a permissão.
- **Alternativas:** Claude Haiku 5.5; Claude Sonnet 5.6.
- **O que ganho:** roda em uma só região, então a permissão cobre um único recurso. Custa US$ 0,06 por milhão de tokens de entrada e US$ 0,24 de saída.
- **O que perco:** a qualidade não foi comparada com a dos outros modelos. No teste de acesso, ele não seguiu à risca a instrução "Responda apenas: ok".
- **Quando eu mudaria:** se inventasse informação ou ignorasse o `SEM_RESPOSTA` mesmo depois do ajuste da instrução. Para um modelo Claude, a permissão também muda, porque a chamada passa por mais de uma região.

### D3: duas barreiras para a pergunta sem resposta
- **Escolha:** o limiar de 0.33 e, depois dele, o marcador `SEM_RESPOSTA`.
- **Alternativas:** só o limiar; Adaptive RAG ou Corrective RAG, que decidem o caminho da busca ou avaliam o trecho em etapas extras.
- **O que ganho:** o limiar mede palavras parecidas, e não se a resposta está no trecho. "O plano de saúde cobre dentista?" tem score 0.58, e o trecho não fala de dentista.
- **O que perco:** a segunda barreira depende do modelo, que pode recusar uma pergunta válida ou responder uma sem resposta.
- **Quando eu mudaria:** com um corpus grande e perguntas que exigem vários documentos, uma técnica com etapas extras poderia compensar. Aqui são 46 seções, `buscar()` não pode mudar e a busca acerta as 9 perguntas na primeira posição.

### D4: leitura de `trusted/` a cada execução
- **Escolha:** ler dois arquivos Parquet de `trusted/`, `documentos` e os chunks vigentes (D7), direto do S3, em toda invocação, com a biblioteca `fastparquet`.
- **Alternativas:** ler o CSV e os documentos de `raw/`; consultar as tabelas pelo Athena; ler com `pyarrow`; guardar o índice na memória entre execuções.
- **O que ganho:** o assistente usa o dado que passou pelas validações da Parte 3, sem repetir a divisão em seções. A permissão cobre só dois arquivos, sem listar o bucket. Com o Athena, seriam necessárias permissões do Athena, do Glue e de gravação de resultados. Com `pyarrow`, o pacote teria 389 MB, acima do limite.
- **O que perco:** uma dependência nova. Uma mudança em `raw/`, inclusive uma revogação, só chega às respostas depois que a transformação roda, e hoje ela é manual.
- **Quando eu mudaria:** o usuário propôs guardar o índice pronto em `refined/`, gravado por outra Lambda. A decisão foi adiada depois da medição na AWS (veja "Mudanças em relação ao plano"). A proposta está em `docs/melhorias-futuras.md`.

### D5: uma só `responder()` para as duas versões
- **Escolha:** `responder()` recebe a função que escreve a resposta. Na versão extrativa, ela devolve o próprio trecho.
- **Alternativas:** duas funções separadas.
- **O que ganho:** limiar, `FONTE` e `SCORE` passam pelo mesmo código, então só a redação muda na comparação. A lógica não importa biblioteca da AWS.
- **O que perco:** um parâmetro a mais em `responder()`.
- **Quando eu mudaria:** se as versões passassem a ter regras diferentes.

### D6: fidelidade julgada por uma pessoa
- **Escolha:** o usuário classifica cada resposta como fiel, parcial ou infiel, com o motivo, vendo o trecho e o gabarito ao lado.
- **Alternativas:** outro modelo como juiz (LLM-as-a-judge).
- **O que ganho:** o julgamento não depende de um segundo modelo, que também erra e tem custo.
- **O que perco:** não é automático, e o critério é de uma pessoa só.
- **Quando eu mudaria:** com centenas de respostas.

### D7: leitura só dos vigentes
- **Escolha:** a função lê `documentos` e a partição `status=vigente` de `chunks`. A role não tem acesso à partição `status=revogada`, e o índice TF-IDF usa os 43 chunks vigentes.
- **Alternativas:** ler as duas partições, com o índice dos 46 chunks (ADR-011, a primeira versão desta Parte); permitir a pasta `status=vigente/` inteira, em vez do arquivo.
- **O que ganho:** menor privilégio. Um revogado fica fora da resposta por três proteções: a política, a checagem entre as tabelas e o filtro de `buscar()`, que usa o `status` de `documentos`. Há também uma leitura a menos no S3.
- **O que perco:** a Lambda e o assistente local, que segue a ADR-011, têm scores um pouco diferentes (P02: 0.49 e 0.47). Revogar uma política passa a mudar o score das outras. Em uma simulação local, revogar a POL-001 ou o FAQ-001 levou a P05 de 0.331 para menos de 0.330, e ela viraria `nao_encontrado`. Depois de uma revogação, é preciso rodar `comparar.py` de novo.
- **Quando eu mudaria:** se o assistente precisasse responder sobre regras antigas.

## Regras desta Parte
- `src/busca.py` não muda, e o limiar continua em 0.33.
- `FONTE` e `SCORE` vêm de `buscar()`. Quando o status é `nao_encontrado`, `FONTE` é `nenhuma`.
- Se os documentos vigentes de `documentos` não forem os mesmos da partição vigente de `chunks`, a função para com erro. Um revogado que ainda esteja nessa partição também é erro. Isso cobre uma transformação interrompida no meio da gravação.
- Se o Bedrock falhar, a função para com erro. Ela não troca para a versão extrativa em silêncio.
- As medidas de custo e latência ficam fora dos cinco campos. A latência separa a leitura do S3, a montagem do índice, o modelo e o total.
- A primeira execução, mais lenta, é registrada à parte e não entra na comparação de latência.
- Além das 10 perguntas, "O plano de saúde cobre dentista?" testa a segunda barreira.

## Recursos, permissões e custo

| Recurso | Para que serve | Permissão necessária | Custo esperado | Como remover |
|---|---|---|---|---|
| Função `horizonte-assistente` | Responder às perguntas | Usuário: criar e invocar | Dentro do nível gratuito esperado | `terraform destroy` |
| Role `horizonte-assistente-role` | Identidade da função | Ler `documentos` e a partição vigente de `chunks`, invocar um modelo e escrever os próprios logs | Sem custo | `terraform destroy` |
| Log group `/aws/lambda/horizonte-assistente` | Logs, com retenção de 14 dias | Usuário: criar | Centavos, no máximo | `terraform destroy` |
| Objeto `artefatos/assistente.zip` | Pacote da função, mais de 60 MB | Usuário: gravar no bucket | Cerca de US$ 0,002 por mês | `terraform destroy` |
| Chamadas ao Nova Lite | Escrever as respostas | Role: `bedrock:InvokeModel` só nesse modelo | Cerca de US$ 0,0003 por rodada de 9 chamadas (300 tokens de entrada e 60 de saída cada) | Não se aplica |

Os preços do Bedrock vieram da lista pública de preços da AWS para `us-east-1`, em 29/12/2026. O custo medido do modelo foi de US$ 0,000122 nas 10 perguntas da versão gerada (1.509 tokens de entrada e 129 de saída), sem contar a Lambda nem o S3.

## Mudanças em relação ao plano
- 29/12/2026, no desenho: a IA recomendou um script local com role própria, por supor que a Lambda exigiria imagem de contêiner. O usuário quis tudo na nuvem, e a medição do pacote mostrou que o `.zip` cabe.
- 29/12/2026, no desenho: a IA recomendou o Claude Haiku 5.5. O usuário escolheu o Nova Lite, por considerá-lo suficiente, com a opção de trocar.
- 29/12/2026, no desenho: a IA planejou ler de `raw/`, por entender que o enunciado pedia isso. O usuário apontou que o enunciado diz "do bucket" e que o dado já está separado em `trusted/`. Um teste local com os Parquet gerados pela transformação deu, nas 10 perguntas, o mesmo resultado da leitura atual (D4).
- 29/12/2026, na execução: o usuário decidiu deixar o índice pronto em `refined/` para depois. A medição na AWS mostrou 4 ms para montar o índice, de 459 ms no total da versão gerada (medianas).
- 29/12/2026, na execução: a instrução ao modelo não foi ajustada. O usuário julgou 5 respostas fiéis e 4 parciais, nenhuma infiel. As parciais são omissões, e ficaram registradas como resultado.
- 29/12/2026, na execução: um teste do usuário com outras palavras, "E eu posso pedir minhas ferias com quantos dias antes?", deu `nao_encontrado`, embora a resposta exista. A busca trouxe outro trecho em primeiro lugar, e o modelo recusou. `buscar()` não pode mudar, então o caso ficou como limite conhecido.
- 29/12/2026, no fechamento: a justificativa da partição em `saidas.md` (2.4) dizia que o assistente filtraria por `status` na leitura. Foi corrigida: ele lê as duas partições direto do S3.
- 29/12/2026, na revisão do código: `comparar.py` só conferia o `STATUS` e a `FONTE` esperados na versão extrativa. Passou a conferir as duas versões, e uma recusa indevida do modelo agora aparece como divergência. O resultado registrado não muda: as 9 respostas geradas deram `encontrado`.
- 29/12/2026, depois do fechamento: a função deixou de ler a partição revogada (D7), por proposta do usuário. A ADR-011 deixa de valer na Lambda e continua no assistente local. Nas 10 perguntas e na do dentista, a fonte e o status não mudaram. A redação da P06 mudou, e o usuário a julgou fiel. As demais respostas são idênticas, e o julgamento anterior foi mantido. Medianas da versão gerada: leitura de 107 para 80 ms e total de 459 para 440 ms, com uma só medição por pergunta.
- 29/12/2026, na mesma correção: o `apply` e os testes na AWS foram rodados pela IA, com autorização do usuário para cada etapa. A regra do projeto é o usuário rodar.
- 30/12/2026, no stretch: a chamada ao modelo passou a usar um guardrail, e a pergunta vai em um bloco separado do trecho. As evidências desta Parte são anteriores a isso. Veja `docs/partes/stretch.md`.
- 30/12/2026, na revisão final: o julgamento da P01 passou de parcial para fiel, porque a aprovação do gestor não foi perguntada e não muda os 30 dias, o mesmo critério já usado em P03 e P04. Ficam 6 fiéis e 3 parciais (P02, P07 e P08), nenhuma infiel.

Para a questão 2 de `reflexao.md`: o usuário apontou a P02 como a resposta gerada pior que a extrativa, porque omite os dias presenciais obrigatórios e pode confundir quem pergunta.

Em um clone novo, rodar `infra/empacotar_assistente.sh` antes de `terraform plan`, inclusive na remoção da Parte 5.

## Uso de IA

Ferramenta: Claude Code.

| Sugestão da IA | Decisão | Motivo do usuário |
|---|---|---|
| Script local com role própria | Rejeitada: o assistente roda em uma Lambda (D1) | O objetivo do projeto é rodar tudo na nuvem, então não fazia sentido o assistente ficar no computador |
| Claude Haiku 5.5 | Rejeitada: Amazon Nova Lite (D2) | É mais que suficiente para o objetivo do assistente, principalmente pelo custo baixo. Seria interessante comparar as respostas de vários modelos para a mesma pergunta |
| Ler os documentos de `raw/` | Rejeitada: leitura de `trusted/` (D4) | O enunciado fala em bucket, e não em `raw/`. Em `trusted/`, o dado já passou por verificações e está separado em chunks vigentes e revogados, o que simplifica o trabalho |
| Marcador `SEM_RESPOSTA` como segunda barreira (D3) | Aceita | Os testes mostraram trechos com score bom que não respondiam à pergunta. O marcador reduz esse problema sem alterar `buscar()` |
| Adiar a restrição da leitura aos vigentes | Rejeitada: feita agora, por proposta do usuário (D7) | Menor privilégio: os revogados nunca entram na resposta, então a role não precisa lê-los |

Como o resultado foi validado: 18 cenários com `assert`, com S3, Bedrock e Lambda simulados, rodados no projeto e dentro do pacote; 1 cenário em `verificar_transformacao.py`, em que o assistente lê os Parquet gerados pela transformação real; `terraform plan` conferido antes de cada `apply`; hash do pacote igual ao da AWS; acesso negado com erro real; 22 respostas reais conferidas por `comparar.py`; fidelidade julgada pelo usuário.

## Critério de pronto
- [x] Evidência em `saidas.md` com saída real
- [x] Nível 5 da rubrica conferido
- [x] Decisões e mudanças registradas
- [x] Uso de IA anotado

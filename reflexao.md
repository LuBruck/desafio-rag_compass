# Reflexão

## 1. Qual decisão técnica você mudaria se fizesse o desafio de novo? Por quê?

Eu mudaria a passagem de `raw/` para `trusted/`, que hoje depende de um comando manual. Escolhi assim porque a transformação precisa do corpus completo, e com 12 arquivos o comando bastava. O problema é que um documento novo em `raw/` só chega ao assistente se alguém lembrar de rodar a transformação. Se fizesse de novo, ela rodaria sozinha com a chegada dos dados, usando o EventBridge.

Só trocar o gatilho, porém, não resolveria, porque traria outras decisões. A primeira é o que dispara a transformação. Se for cada documento, uma carga de 12 arquivos gera 12 execuções, e as primeiras falham, porque hoje a função exige que os documentos e o `metadados.csv` coincidam. Se for só o `metadados.csv`, há uma execução por carga, mas ele precisa ser enviado por último, e mudar um único documento obriga a reenviá-lo. A segunda é a concorrência: com duas execuções ao mesmo tempo, a mais antiga pode terminar depois e sobrescrever a mais nova. Seria preciso limitar a função a uma execução por vez, e aí os eventos passam a esperar, o que pede uma fila, com um destino para os que falharem. A terceira é o documento que chega sem metadados, ou o contrário: ele não pode ir para `trusted/`, mas também não deveria travar os outros, então precisaria ficar registrado como pendente até a outra parte chegar.

Eu começaria pelo gatilho no `metadados.csv`, que é o mais simples e mantém as tabelas completas. O disparo por documento, com fila e controle de pendências, só valeria a pena com mais documentos e envios frequentes.

Também daria uso à zona `refined`, que ficou vazia. Uma nova Lambda gravaria nela os dados já prontos para a busca, e o assistente leria somente dali. O ganho principal não seria a velocidade, porque montar o índice leva cerca de 5 ms de uma resposta de 440 ms. Seria a separação: o assistente cuidaria só da consulta, com permissão para ler um único lugar. Em troca, haveria mais uma função e o cuidado de refazer esse arquivo a cada mudança, para uma política revogada não continuar nas respostas. Por fim, eu planejaria o guardrail desde o início. Ele entrou só no final, e por isso precisei mexer no código e na permissão de um assistente que já estava pronto e testado.

## 2. Em qual pergunta de `perguntas_gabarito.csv` a resposta gerada foi pior que a extrativa? O que explica a diferença?

Na P02, "Quantos dias por semana posso trabalhar de forma remota?". A versão gerada respondeu "Você pode trabalhar de forma remota em até 3 dias por semana". O número está certo, mas ela não diz que terça-feira e quinta-feira são presenciais, o que a versão extrativa mostra, porque devolve o trecho inteiro. Quem lê só a resposta gerada pode entender que escolhe os dias.

A diferença vem da forma de responder. O modelo resume o trecho para atender exatamente ao que foi perguntado, e a pergunta fala só em quantidade. A condição foi tratada como detalhe, mesmo com a instrução de manter prazos e condições. Não foi invenção, foi omissão, e ela é difícil de perceber porque a frase parece completa. Por isso a FONTE continua importante na versão gerada.

## 3. Qual permissão você removeu ou reduziu durante o desafio? O que mudou?

Reduzi a leitura da função do assistente. Na primeira versão, ela podia ler as duas partições da tabela `chunks`, a vigente e a revogada, e a busca descartava os revogados depois. Como eles nunca entram na resposta, a função não precisava desse acesso, e retirei a partição revogada da política.

Com isso, a POL-004 passou a ter duas proteções: o filtro da busca, que continua igual, e o IAM, que nega a leitura do arquivo. Nas 10 perguntas, a fonte e o status não mudaram. O score da P02 foi de 0.47 para 0.49, porque o índice passou a usar só os trechos vigentes, e a mediana da leitura caiu de 107 para 80 ms, com uma medição por pergunta.

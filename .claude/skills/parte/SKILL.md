---
name: parte
description: Conduz uma Parte (0 a 5) do Desafio 1 da AWS, das perguntas ao fechamento com evidência. Use quando o usuário invocar /parte N.
argument-hint: [número da Parte, 0 a 5]
disable-model-invocation: true
---

# Parte $ARGUMENTS

Siga `.claude/conventions/fluxo-partes.md`. Se o número estiver vazio ou fora de 0 a 5, pergunte qual é a Parte. Se `docs/partes/parte-N.md` já existir, retome da fase em que parou.

## Fase 1: contexto (somente leitura)
- Leia a Parte e a linha da rubrica em `docs/DESAFIO.md`, os `docs/partes/parte-*.md` anteriores e o código envolvido.
- Se a Parte anterior não cumpriu o critério de pronto, diga o que falta e pergunte se deve seguir mesmo assim.
- Consulte a skill da AWS pertinente quando houver uma. Confira preços e limites na documentação, não de memória.

## Fase 2: perguntas e arquitetura
- Pergunte só o que muda o desenho, até 4 perguntas por rodada.
- Apresente 2 ou 3 arquiteturas viáveis com ganhos, perdas, custo e permissões, e recomende uma. Se só uma fizer sentido, diga isso em vez de criar alternativas artificiais.
- Espere a escolha do usuário.

## Fase 3: documento e plano
- Escreva `docs/partes/parte-N.md` a partir de `docs/partes/_modelo.md`.
- Delegue o passo a passo ao subagent `planejador`, com saída em `.claude/plans/<AAAA-MM-DD>-parte-N.md`. Ele não vê a conversa: envie as respostas, a arquitetura escolhida e os caminhos de `.claude/CLAUDE.md` e do documento da Parte. Avise que o projeto não usa pytest e que passos na AWS devem ser marcados como "usuário executa".
- Mostre um resumo e peça aprovação. Não implemente antes dela.

## Fase 4: execução
- Código local: delegue ao subagent `implementador`, somente os passos locais.
- Passos na AWS: entregue um bloco por vez e espere a saída colada antes do próximo.

## Fase 5: fechamento
- Escreva a evidência em `saidas.md` a partir das saídas reais, com o ID da conta mascarado.
- Percorra o critério de pronto item a item e diga o que passou e o que falta.
- Pergunte o que o usuário aceitou ou rejeitou da IA e por quê. Não invente essa resposta.
- Sugira `/revisar` e pergunte antes de commitar.

# Fluxo por Partes

## Regra principal: perguntar antes de mudar
- Ler arquivos e pesquisar é livre.
- Antes de criar ou editar arquivos, commitar ou mexer na AWS: perguntar o que estiver em aberto e esperar o ok do usuário.
- Não perguntar o que o código ou o enunciado já responde. Toda pergunta traz uma recomendação com o motivo.
- Um plano aprovado autoriza somente os passos dele. Se algo sair do plano, parar e perguntar.

## Uma Parte por vez
- Ordem: 0 (setup), 1 (ingestão), 2 (catálogo), 3 (qualidade), 4 (Bedrock), 5 (custo e operação). Stretch só depois da 5.
- Cada Parte começa com `/parte N`. A próxima só começa quando a atual cumprir o critério de pronto.
- Decisões ficam em `docs/partes/parte-N.md` (versionado, modelo em `docs/partes/_modelo.md`). O passo a passo fica em `.claude/plans/` (local).
- Mudança de decisão não apaga a anterior: registrar na seção "Mudanças em relação ao plano". Isso alimenta `reflexao.md`.

## AWS: Claude prepara, o usuário roda
- Entregar cada comando com: o que faz, custo esperado, como conferir e como desfazer.
- O usuário executa e cola a saída. Nunca inventar nem presumir uma saída: sem saída real, a evidência fica pendente.
- Todo recurso criado entra na tabela de recursos do documento da Parte, base da limpeza na Parte 5.

## Critério de pronto de uma Parte
1. Evidência pedida no enunciado está em `saidas.md`, com saída real.
2. Dimensão correspondente da rubrica conferida contra o nível 5.
3. Decisões, tradeoffs e mudanças registrados em `docs/partes/parte-N.md`.
4. Uso de IA da Parte anotado: o que foi pedido, como foi validado, o que foi aceito ou rejeitado e por quê.

## Travas automáticas
- `src/busca.py` não pode ser editado nem commitado.
- Segredos e ID de conta são barrados em qualquer arquivo. Nome de bucket é barrado em `src/`, `infra/` e `sql/`.
- Comandos que alteram a AWS ou geram custo pedem confirmação. Scripts que usam boto3 não são detectados: avisar antes de executá-los.
- Não contornar uma trava. Se ela errar, explicar o caso e perguntar.

# Parte 5: custo e operação

Situação: concluída em 30/12/2026.

## Objetivo e rubrica
Mostrar que o custo é conhecido e que o ambiente está sob controle: estimativa mensal com premissas, localização dos logs e lista do que foi removido.

Dimensão 6 da rubrica (Documentação, custo e uso de IA). O nível 3 exige README com decisões, custo estimado e "Como usei IA". O nível 5 exige também trade-offs explícitos e a rejeição justificada de uma sugestão da IA.

## Arquitetura
Não há componente novo. A Parte mede, documenta e limpa o que as anteriores criaram.

## Decisões e tradeoffs

### D1: remover só os resultados do Athena
- **Escolha:** apagar `athena-resultados/` e manter todo o resto.
- **Alternativas:** `terraform destroy` de tudo, que era o plano até aqui.
- **O que ganho:** o ambiente continua disponível para conferência e para as melhorias, sem recurso cobrado por hora.
- **O que perco:** a conta fica com recursos ativos, que alguém precisa lembrar de remover. O armazenamento custa cerca de US$ 0,002 por mês.
- **Quando eu mudaria:** ao fim do programa, ou se entrasse um recurso com cobrança contínua.

### D2: estimativa sem o nível gratuito
- **Escolha:** preço público, antes de descontos, com 1.000 perguntas, 4 recargas e 100 consultas por mês.
- **Alternativas:** descontar o nível gratuito, o que zeraria a Lambda e os logs.
- **O que ganho:** um valor que não depende do que mais roda na conta.
- **O que perco:** a estimativa fica acima do custo provável.
- **Quando eu mudaria:** com um mês de uso real para comparar.

### D3: log de invocação do Bedrock desativado
- **Escolha:** usar o log do assistente, que já traz tokens, latência e a intervenção do guardrail.
- **Alternativas:** ativar o log de invocação do Bedrock, que pode guardar a pergunta e a resposta.
- **O que ganho:** nenhum recurso novo, e o texto das perguntas não fica guardado.
- **O que perco:** não dá para rever o conteúdo de uma resposta passada nem saber qual filtro bloqueou.
- **Quando eu mudaria:** se fosse preciso investigar respostas de usuários reais.

## Regras desta Parte
- O CSV da estimativa entra no repositório sem as colunas que identificam a conta.
- Nada além de `athena-resultados/` é removido.

## Recursos, permissões e custo
Nenhum recurso foi criado. O que foi removido e o que continua ativo está em `saidas.md`, seções 5.3 e 5.4.

## Mudanças em relação ao plano
- 30/12/2026: o plano era rodar `terraform destroy` por último. O usuário decidiu manter os recursos e apagar só os resultados do Athena (D1).
- 30/12/2026: a primeira estimativa, de US$ 0,09, não incluía o guardrail. Com ele e com a duração maior da Lambda, foi para US$ 0,71.
- 30/12/2026: na conferência do CSV, a entrada do Nova Lite estava com 2 mil tokens, em vez de 200 mil. O usuário corrigiu na calculadora, e o total passou de US$ 0,697 para US$ 0,709.
- 30/12/2026: a exclusão foi rodada pela IA, com autorização do usuário. A regra do projeto é o usuário rodar.
- 30/12/2026: `docs/melhorias-futuras.md` tratava o teste ampliado do fluxo completo como obrigatório antes da remoção dos recursos. O usuário esclareceu que o teste a que se referia era o da Parte 3: o CSV com a `area_responsavel` da POL-006 vazia (`saidas.md`, seções 3.4 a 3.6). O teste ampliado não foi feito e não é obrigatório.

## Uso de IA

Ferramenta: Claude Code.

| Sugestão da IA | Decisão | Motivo do usuário |
|---|---|---|
| Premissas de uso para a calculadora | Aceita | É uma média razoável como base para uma empresa pequena, que usaria o assistente só às vezes |
| Remover tudo com `terraform destroy` ao final | Rejeitada: só os resultados do Athena foram apagados (D1) | Permite revisar o trabalho e ver como ele foi feito na conta da AWS. O custo é bem mais baixo que o limite |
| Deixar o CSV fora do repositório, pelo `.gitignore` | Rejeitada: o arquivo entra sem as colunas da conta | Bastava apagar as informações da conta |

Como o resultado foi validado: soma das 11 linhas do CSV igual ao total da calculadora; contagem de objetos por prefixo antes e depois da exclusão; log groups, histórico do Athena e CloudTrail consultados na conta.

## Critério de pronto
- [x] Evidência em `saidas.md` com saída real
- [x] Nível 5 da rubrica conferido
- [x] Decisões e mudanças registradas
- [x] Uso de IA anotado

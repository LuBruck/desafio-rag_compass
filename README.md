# Assistente RAG da Horizonte Tech na AWS

Desafio 1 da Fase 2. As evidências de cada Parte estão em `saidas.md`, e as decisões detalhadas, em `docs/partes/`.

## Decisões

### Infraestrutura com Terraform

A infraestrutura é criada com Terraform, na pasta `infra/`.

- **Por quê:** é mais fácil ver como a infraestrutura foi estruturada, replicar em outro lugar, mudar algo e versionar.
- **O que se perde:** é mais uma ferramenta para instalar e um arquivo de estado para preservar. Para um ambiente deste tamanho, a AWS CLI bastaria.
- **Credenciais:** são temporárias, obtidas por SSO com o perfil `AlunoAdmin`. Não há usuário do IAM nem chave permanente.
- **Fora do repositório:** as credenciais e o arquivo de estado (`terraform.tfstate`), que contém o ID da conta.
- **Evidência:** o código Terraform não a substitui. A política IAM, a configuração do evento e os logs são registrados em texto no `saidas.md`.
- **Remoção:** `terraform destroy` e, em seguida, conferência no console, em `us-east-1`, de que tudo foi removido.

Os comandos para recriar o ambiente estão em `docs/partes/parte-0.md`.

### Controle de idempotência fora das três zonas

O registro de cada arquivo recebido fica em `controle/ingestao/`, e não em `trusted/`, que guarda somente dado validado. A escrita condicional do S3 evita registros duplicados sem adicionar outro serviço, como o DynamoDB. Os tradeoffs estão na decisão D2 de `docs/partes/parte-0.md`.

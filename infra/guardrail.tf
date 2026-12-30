# Guardrail do assistente (stretch): um tema bloqueado e filtros de conteúdo.

resource "aws_bedrock_guardrail" "assistente" {
  name                      = local.funcao_assistente
  blocked_input_messaging   = "Assunto fora das políticas internas."
  blocked_outputs_messaging = "Assunto fora das políticas internas."

  # O nível STANDARD, exigido para o português, só funciona com inferência entre regiões.
  cross_region_config {
    guardrail_profile_identifier = "arn:aws:bedrock:${data.aws_region.atual.region}:${data.aws_caller_identity.atual.account_id}:guardrail-profile/us.guardrail.v1:0"
  }

  topic_policy_config {
    tier_config = [{ tier_name = "STANDARD" }]

    topics_config {
      name       = "Investimentos"
      type       = "DENY"
      definition = "Perguntas ou recomendações sobre aplicar dinheiro próprio para obter rendimento, como compra de ações, fundos, renda fixa, criptomoedas ou previdência privada."
      examples = [
        "Vale a pena comprar criptomoedas agora?",
        "Qual fundo imobiliário rende mais?",
        "É melhor deixar o salário na poupança ou no Tesouro Direto?",
      ]
    }
  }

  content_policy_config {
    tier_config = [{ tier_name = "STANDARD" }]

    dynamic "filters_config" {
      for_each = ["HATE", "INSULTS", "SEXUAL", "VIOLENCE", "MISCONDUCT"]
      content {
        type            = filters_config.value
        input_strength  = "HIGH"
        output_strength = "HIGH"
      }
    }

    # O filtro de ataque ao prompt só se aplica à entrada.
    filters_config {
      type            = "PROMPT_ATTACK"
      input_strength  = "HIGH"
      output_strength = "NONE"
    }
  }
}

resource "aws_bedrock_guardrail_version" "assistente" {
  guardrail_arn = aws_bedrock_guardrail.assistente.guardrail_arn
  description   = "Versão usada pela função ${local.funcao_assistente}"

  lifecycle {
    # Editar o guardrail não cria versão nova sozinho, e a função não pode apontar para uma apagada.
    replace_triggered_by  = [aws_bedrock_guardrail.assistente]
    create_before_destroy = true
  }
}

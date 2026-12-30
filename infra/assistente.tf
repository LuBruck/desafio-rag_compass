# Assistente (Parte 4): Lambda que lê trusted/ e responde com o Bedrock.
# Antes de plan ou apply, rodar infra/empacotar_assistente.sh, que monta build/assistente.

locals {
  funcao_assistente = "horizonte-assistente"
}

# Identidade e logs da função

resource "aws_iam_role" "assistente" {
  name               = "${local.funcao_assistente}-role"
  assume_role_policy = file("${path.module}/confianca-lambda.json")
}

resource "aws_iam_role_policy" "assistente" {
  name = "${local.funcao_assistente}-permissoes"
  role = aws_iam_role.assistente.id
  policy = templatefile("${path.module}/politica-assistente.json", {
    BUCKET   = aws_s3_bucket.dados.id
    REGIAO   = data.aws_region.atual.region
    ID_CONTA = data.aws_caller_identity.atual.account_id
    FUNCAO   = local.funcao_assistente
    MODELO   = var.modelo_id

    GUARDRAIL_ARN    = aws_bedrock_guardrail.assistente.guardrail_arn
    GUARDRAIL_VERSAO = aws_bedrock_guardrail_version.assistente.version
  })
}

resource "aws_cloudwatch_log_group" "assistente" {
  name              = "/aws/lambda/${local.funcao_assistente}"
  retention_in_days = 14
}

# Função

data "archive_file" "assistente" {
  type        = "zip"
  source_dir  = "${path.module}/build/assistente"
  output_path = "${path.module}/build/assistente.zip"
}

# O zip passa do limite de envio direto para a Lambda, então vai pelo S3.
resource "aws_s3_object" "assistente" {
  bucket      = aws_s3_bucket.dados.id
  key         = "artefatos/assistente.zip"
  source      = data.archive_file.assistente.output_path
  source_hash = data.archive_file.assistente.output_base64sha256
}

resource "aws_lambda_function" "assistente" {
  function_name    = local.funcao_assistente
  role             = aws_iam_role.assistente.arn
  runtime          = "python3.12"
  architectures    = ["x86_64"]
  handler          = "src.lambda_assistente.handler.handler"
  s3_bucket        = aws_s3_object.assistente.bucket
  s3_key           = aws_s3_object.assistente.key
  source_code_hash = data.archive_file.assistente.output_base64sha256
  memory_size      = 1024
  timeout          = 60

  environment {
    variables = {
      BUCKET           = aws_s3_bucket.dados.id
      MODELO_ID        = var.modelo_id
      GUARDRAIL_ID     = aws_bedrock_guardrail.assistente.guardrail_id
      GUARDRAIL_VERSAO = aws_bedrock_guardrail_version.assistente.version
    }
  }

  # A role não pode criar o log group, então ele precisa existir antes da primeira execução.
  depends_on = [aws_cloudwatch_log_group.assistente, aws_iam_role_policy.assistente]
}

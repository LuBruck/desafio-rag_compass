locals {
  funcao          = "horizonte-ingestao"
  pasta_da_funcao = "${path.module}/../src/lambda_ingestao"
}

data "aws_caller_identity" "atual" {}
data "aws_region" "atual" {}

# Data lake

resource "aws_s3_bucket" "dados" {
  bucket = var.bucket

  # Permite que o destroy apague o bucket com objetos dentro. Aceitável só porque os dados
  # são sintéticos e podem ser reenviados.
  force_destroy = true
}

resource "aws_s3_bucket_public_access_block" "dados" {
  bucket                  = aws_s3_bucket.dados.id
  block_public_acls       = true
  ignore_public_acls      = true
  block_public_policy     = true
  restrict_public_buckets = true
}

resource "aws_s3_object" "zona" {
  for_each = toset(["raw", "trusted", "refined"])

  bucket  = aws_s3_bucket.dados.id
  key     = "${each.key}/"
  content = ""
}

# Identidade e logs da função

resource "aws_iam_role" "ingestao" {
  name               = "${local.funcao}-role"
  assume_role_policy = file("${path.module}/confianca-lambda.json")
}

resource "aws_iam_role_policy" "ingestao" {
  name = "${local.funcao}-permissoes"
  role = aws_iam_role.ingestao.id
  policy = templatefile("${path.module}/politica-lambda.json", {
    BUCKET   = aws_s3_bucket.dados.id
    REGIAO   = data.aws_region.atual.region
    ID_CONTA = data.aws_caller_identity.atual.account_id
    FUNCAO   = local.funcao
  })
}

resource "aws_cloudwatch_log_group" "ingestao" {
  name              = "/aws/lambda/${local.funcao}"
  retention_in_days = 14
}

# Função

data "archive_file" "funcao" {
  type        = "zip"
  output_path = "${path.module}/build/funcao.zip"

  source {
    filename = "handler.py"
    content  = file("${local.pasta_da_funcao}/handler.py")
  }

  source {
    filename = "registro.py"
    content  = file("${local.pasta_da_funcao}/registro.py")
  }
}

resource "aws_lambda_function" "ingestao" {
  function_name    = local.funcao
  role             = aws_iam_role.ingestao.arn
  runtime          = "python3.12"
  handler          = "handler.handler"
  filename         = data.archive_file.funcao.output_path
  source_code_hash = data.archive_file.funcao.output_base64sha256
  memory_size      = 128
  timeout          = 10

  environment {
    variables = { BUCKET = aws_s3_bucket.dados.id }
  }

  # A role não pode criar o log group, então ele precisa existir antes da primeira execução.
  depends_on = [aws_cloudwatch_log_group.ingestao, aws_iam_role_policy.ingestao]
}

# Ingestão por evento

resource "aws_lambda_permission" "s3_invoca_ingestao" {
  action         = "lambda:InvokeFunction"
  function_name  = aws_lambda_function.ingestao.function_name
  principal      = "s3.amazonaws.com"
  source_arn     = aws_s3_bucket.dados.arn
  source_account = data.aws_caller_identity.atual.account_id
}

resource "aws_s3_bucket_notification" "ingestao" {
  bucket = aws_s3_bucket.dados.id

  lambda_function {
    lambda_function_arn = aws_lambda_function.ingestao.arn
    events              = ["s3:ObjectCreated:*"]
    filter_prefix       = "raw/"
  }

  # O marcador raw/ precisa existir antes, para não disparar a função.
  depends_on = [aws_lambda_permission.s3_invoca_ingestao, aws_s3_object.zona]
}

locals {
  funcao = "horizonte-ingestao"

  # Parte 0: código que só testa as permissões. A Parte 1 troca pelo código de ingestão.
  codigo_da_funcao = "${path.module}/../src/teste_acesso_negado/handler.py"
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
  source_file = local.codigo_da_funcao
  output_path = "${path.module}/build/funcao.zip"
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

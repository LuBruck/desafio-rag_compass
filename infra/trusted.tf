# Zona trusted (transformação para Parquet), catálogo do Glue, inclusive da origem raw, e consultas no Athena.

locals {
  funcao_transformacao   = "horizonte-transformacao"
  pasta_da_transformacao = "${path.module}/../src/lambda_transformacao"

  colunas_documentos = [
    { nome = "doc_id", tipo = "string" },
    { nome = "titulo", tipo = "string" },
    { nome = "area_responsavel", tipo = "string" },
    { nome = "vigencia_inicio", tipo = "date" },
    { nome = "versao", tipo = "string" },
    { nome = "status", tipo = "string" },
    { nome = "arquivo", tipo = "string" },
  ]

  # Usadas pela tabela e pelas partições: se divergirem, o Athena recusa a consulta.
  colunas_chunks = [
    { nome = "doc_id", tipo = "string" },
    { nome = "secao", tipo = "string" },
    { nome = "texto", tipo = "string" },
  ]

  parquet = {
    entrada = "org.apache.hadoop.hive.ql.io.parquet.MapredParquetInputFormat"
    saida   = "org.apache.hadoop.hive.ql.io.parquet.MapredParquetOutputFormat"
    serde   = "org.apache.hadoop.hive.ql.io.parquet.serde.ParquetHiveSerDe"
  }

  parametros_da_tabela = {
    classification = "parquet"
    EXTERNAL       = "TRUE"
  }
}

# Identidade e logs da função

resource "aws_iam_role" "transformacao" {
  name               = "${local.funcao_transformacao}-role"
  assume_role_policy = file("${path.module}/confianca-lambda.json")
}

resource "aws_iam_role_policy" "transformacao" {
  name = "${local.funcao_transformacao}-permissoes"
  role = aws_iam_role.transformacao.id
  policy = templatefile("${path.module}/politica-transformacao.json", {
    BUCKET   = aws_s3_bucket.dados.id
    REGIAO   = data.aws_region.atual.region
    ID_CONTA = data.aws_caller_identity.atual.account_id
    FUNCAO   = local.funcao_transformacao
  })
}

resource "aws_cloudwatch_log_group" "transformacao" {
  name              = "/aws/lambda/${local.funcao_transformacao}"
  retention_in_days = 14
}

# Função

data "archive_file" "transformacao" {
  type        = "zip"
  output_path = "${path.module}/build/transformacao.zip"

  source {
    filename = "handler.py"
    content  = file("${local.pasta_da_transformacao}/handler.py")
  }

  source {
    filename = "tabelas.py"
    content  = file("${local.pasta_da_transformacao}/tabelas.py")
  }

  # O mesmo chunking do assistente, sem cópia no repositório.
  source {
    filename = "chunking.py"
    content  = file("${path.module}/../src/chunking.py")
  }
}

resource "aws_lambda_function" "transformacao" {
  function_name    = local.funcao_transformacao
  role             = aws_iam_role.transformacao.arn
  runtime          = "python3.12"
  architectures    = ["x86_64"]
  handler          = "handler.handler"
  filename         = data.archive_file.transformacao.output_path
  source_code_hash = data.archive_file.transformacao.output_base64sha256
  layers = [
    "arn:aws:lambda:${data.aws_region.atual.region}:${var.conta_do_layer_pandas}:layer:AWSSDKPandas-Python312:33"
  ]
  # pandas e pyarrow não cabem com folga em 128 MB.
  memory_size = 512
  timeout     = 60

  environment {
    variables = { BUCKET = aws_s3_bucket.dados.id }
  }

  # A role não pode criar o log group, então ele precisa existir antes da primeira execução.
  depends_on = [aws_cloudwatch_log_group.transformacao, aws_iam_role_policy.transformacao]
}

# Catálogo

resource "aws_glue_catalog_database" "horizonte" {
  name = "horizonte_tech"
}

resource "aws_glue_catalog_table" "documentos" {
  name          = "documentos"
  database_name = aws_glue_catalog_database.horizonte.name
  table_type    = "EXTERNAL_TABLE"
  parameters    = local.parametros_da_tabela

  storage_descriptor {
    location      = "s3://${aws_s3_bucket.dados.id}/trusted/documentos/"
    input_format  = local.parquet.entrada
    output_format = local.parquet.saida

    ser_de_info {
      serialization_library = local.parquet.serde
    }

    dynamic "columns" {
      for_each = local.colunas_documentos
      content {
        name = columns.value.nome
        type = columns.value.tipo
      }
    }
  }
}

resource "aws_glue_catalog_table" "chunks" {
  name          = "chunks"
  database_name = aws_glue_catalog_database.horizonte.name
  table_type    = "EXTERNAL_TABLE"
  parameters    = local.parametros_da_tabela

  partition_keys {
    name = "status"
    type = "string"
  }

  storage_descriptor {
    location      = "s3://${aws_s3_bucket.dados.id}/trusted/chunks/"
    input_format  = local.parquet.entrada
    output_format = local.parquet.saida

    ser_de_info {
      serialization_library = local.parquet.serde
    }

    dynamic "columns" {
      for_each = local.colunas_chunks
      content {
        name = columns.value.nome
        type = columns.value.tipo
      }
    }
  }
}

resource "aws_glue_catalog_table" "raw_linhas" {
  name          = "raw_linhas"
  database_name = aws_glue_catalog_database.horizonte.name
  table_type    = "EXTERNAL_TABLE"
  parameters    = { EXTERNAL = "TRUE" }

  storage_descriptor {
    location      = "s3://${aws_s3_bucket.dados.id}/raw/"
    input_format  = "org.apache.hadoop.mapred.TextInputFormat"
    output_format = "org.apache.hadoop.hive.ql.io.HiveIgnoreKeyTextOutputFormat"

    ser_de_info {
      serialization_library = "org.apache.hadoop.hive.serde2.lazy.LazySimpleSerDe"
      # \u0001 não aparece nos arquivos, então a linha do CSV chega inteira, com as vírgulas.
      parameters = { "field.delim" = "\u0001" }
    }

    columns {
      name = "linha"
      type = "string"
    }
  }
}

resource "aws_glue_partition" "chunks" {
  for_each = toset(["vigente", "revogada"])

  database_name    = aws_glue_catalog_database.horizonte.name
  table_name       = aws_glue_catalog_table.chunks.name
  partition_values = [each.key]

  storage_descriptor {
    location      = "s3://${aws_s3_bucket.dados.id}/trusted/chunks/status=${each.key}/"
    input_format  = local.parquet.entrada
    output_format = local.parquet.saida

    ser_de_info {
      serialization_library = local.parquet.serde
    }

    dynamic "columns" {
      for_each = local.colunas_chunks
      content {
        name = columns.value.nome
        type = columns.value.tipo
      }
    }
  }
}

# Consultas

resource "aws_athena_workgroup" "horizonte" {
  name = "horizonte-tech"

  # Sem isso, o histórico de consultas impede a remoção do workgroup.
  force_destroy = true

  configuration {
    enforce_workgroup_configuration = true
    bytes_scanned_cutoff_per_query  = 10485760 # 10 MB, o menor limite aceito

    result_configuration {
      output_location = "s3://${aws_s3_bucket.dados.id}/athena-resultados/"
    }
  }
}

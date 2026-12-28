variable "bucket" {
  description = "Nome do bucket do data lake. Informe por TF_VAR_bucket; não versione o valor."
  type        = string
}

variable "conta_do_layer_pandas" {
  description = "Conta que publica o layer AWSSDKPandas (página de layers da documentação do AWS SDK for pandas). Informe por TF_VAR_conta_do_layer_pandas; não versione o valor."
  type        = string
}

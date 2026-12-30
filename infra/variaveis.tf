variable "bucket" {
  description = "Nome do bucket do data lake. Informe por TF_VAR_bucket; não versione o valor."
  type        = string
}

variable "conta_do_layer_pandas" {
  description = "Conta que publica o layer AWSSDKPandas (página de layers da documentação do AWS SDK for pandas). Informe por TF_VAR_conta_do_layer_pandas; não versione o valor."
  type        = string
}

variable "modelo_id" {
  description = "Modelo do Bedrock que escreve a resposta. Alimenta a função e a permissão da role."
  type        = string
  default     = "amazon.nova-lite-v1:0"
}

"""Escreve a resposta com um modelo do Amazon Bedrock, pela API Converse."""

from typing import Any

from src.config import INSTRUCAO_MODELO, MARCADOR_SEM_RESPOSTA


def gerar_resposta(
    cliente_bedrock: Any,
    modelo_id: str,
    guardrail_id: str,
    guardrail_versao: str,
    pergunta: str,
    trecho: str,
) -> tuple[str, dict[str, int]]:
    """Devolve o texto do modelo, em uma só linha, e as medidas da chamada."""
    retorno = cliente_bedrock.converse(
        modelId=modelo_id,
        system=[{"text": INSTRUCAO_MODELO}],
        # Com guardContent, o guardrail avalia só a pergunta: o trecho pode citar um tema bloqueado.
        messages=[
            {
                "role": "user",
                "content": [
                    {"text": f"Trecho:\n{trecho}\n\nPergunta:\n"},
                    {"guardContent": {"text": {"text": pergunta}}},
                ],
            }
        ],
        guardrailConfig={
            "guardrailIdentifier": guardrail_id,
            "guardrailVersion": guardrail_versao,
        },
        inferenceConfig={"maxTokens": 300, "temperature": 0},
    )
    motivo = retorno["stopReason"]
    interveio = motivo == "guardrail_intervened"
    assert interveio or motivo == "end_turn", f"stopReason inesperado: {motivo}"
    if interveio:
        texto = MARCADOR_SEM_RESPOSTA
    else:
        blocos = retorno["output"]["message"]["content"]
        # Uma quebra de linha do modelo quebraria o formato de cinco campos.
        texto = " ".join(" ".join(bloco.get("text", "") for bloco in blocos).split())
    medidas = {
        "tokens_entrada": retorno["usage"]["inputTokens"],
        "tokens_saida": retorno["usage"]["outputTokens"],
        "latencia_modelo_ms": retorno["metrics"]["latencyMs"],
        "guardrail_interveio": interveio,
    }
    return texto, medidas

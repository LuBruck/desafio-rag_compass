"""Configuracao central: caminhos, parametros e mensagens do assistente."""

from pathlib import Path

# Relativo a raiz do projeto (nao ao cwd), para funcionar tambem a partir de notebooks/.
DATA_DIR = Path(__file__).resolve().parent.parent / "Insumos"
CORPUS_DIR = DATA_DIR / "corpus"
METADADOS_CSV = DATA_DIR / "metadados.csv"
GABARITO_CSV = DATA_DIR / "perguntas_gabarito.csv"

K = 3
THRESHOLD = 0.33

# ADR-009: lista fechada apos o experimento de pre-processamento da P2.
STOPWORDS_PT: list[str] = [
    "a", "o", "as", "os", "um", "uma", "uns", "umas",
    "de", "da", "do", "das", "dos", "em", "no", "na", "nos", "nas",
    "para", "por", "com", "sem", "e", "ou", "que", "se",
    "qual", "quais", "quanto", "quantos", "quanta", "quantas",
    "como", "posso", "pode", "devo", "meu", "minha", "meus", "minhas",
    "politica", "empresa"
]

MSG_NAO_ENCONTRADO = "Não encontrei essa informação nas políticas vigentes. Procure a área de Pessoas e Cultura."
FONTE_NENHUMA = "nenhuma"

# O modelo escreve o marcador quando o trecho não responde: segunda barreira depois do THRESHOLD.
MARCADOR_SEM_RESPOSTA = "SEM_RESPOSTA"
INSTRUCAO_MODELO = (
    "Você responde perguntas de colaboradores sobre as políticas internas da empresa. "
    "Use somente o trecho informado e não acrescente nada que não esteja escrito nele. "
    "Mantenha números, unidades, prazos e condições como aparecem no trecho. "
    "Se o trecho permite ou proíbe o que foi perguntado, diga isso. "
    "Escreva uma resposta curta, em português, em texto puro e em uma só linha. "
    f"Se o trecho não responder à pergunta, escreva somente {MARCADOR_SEM_RESPOSTA}."
)

STATUS_ENCONTRADO = "encontrado"
STATUS_NAO_ENCONTRADO = "nao_encontrado"

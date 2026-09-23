"""Configuracao central: caminhos, parametros e mensagens do assistente."""

from pathlib import Path

# Relativo a raiz do projeto (nao ao cwd), para funcionar tambem a partir de notebooks/.
DATA_DIR = Path(__file__).resolve().parent.parent / "Insumos"
CORPUS_DIR = DATA_DIR / "corpus"
METADADOS_CSV = DATA_DIR / "metadados.csv"
GABARITO_CSV = DATA_DIR / "perguntas_gabarito.csv"

K = 3
THRESHOLD = 0.0  # TODO: definir na varredura da P4 (ADR-014)

# ADR-009: lista fechada apos o experimento de pre-processamento da P2.
STOPWORDS_PT: list[str] = []

MSG_NAO_ENCONTRADO = "Não encontrei essa informação nas políticas vigentes. Procure a área de Pessoas e Cultura."
FONTE_NENHUMA = "nenhuma"

STATUS_ENCONTRADO = "encontrado"
STATUS_NAO_ENCONTRADO = "nao_encontrado"

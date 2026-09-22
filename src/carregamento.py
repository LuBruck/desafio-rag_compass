"""P0 -- leitura de metadados.csv e dos documentos .md do corpus."""

import pandas as pd

from src.config import CORPUS_DIR, METADADOS_CSV


def carregar_documentos() -> pd.DataFrame:
    """Le metadados.csv e o texto completo de cada arquivo .md do corpus.

    Retorna df_docs com as colunas de metadados.csv mais `texto` e `n_palavras`.
    """
    raise NotImplementedError

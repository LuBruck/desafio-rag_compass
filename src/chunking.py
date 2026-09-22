"""P1 -- divisao de cada documento em chunks por secao (##)."""

import pandas as pd


def gerar_chunks(df_docs: pd.DataFrame) -> pd.DataFrame:
    """Divide o texto de cada documento em um chunk por secao "##".

    Descarta o preambulo (titulo "#" e linha "Empresa: ...").
    Retorna df_chunks com: doc_id, titulo, secao, status, texto, n_palavras.
    """
    raise NotImplementedError

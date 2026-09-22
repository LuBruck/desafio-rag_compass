"""Executa P0->P5 e escreve saidas.md.

Esqueleto: cada etapa sera implementada em src/ nas proximas sessoes.
"""

import pandas as pd

from src.carregamento import carregar_documentos
from src.chunking import gerar_chunks
from src.indexacao import construir_indice
from src.avaliacao import avaliar
from src.config import GABARITO_CSV


def main() -> None:
    df_docs = carregar_documentos()
    df_chunks = gerar_chunks(df_docs)
    vetorizador, matriz_chunks = construir_indice(df_chunks)
    df_gabarito = pd.read_csv(GABARITO_CSV)
    avaliar(df_gabarito, df_chunks, vetorizador, matriz_chunks)
    # TODO: escrever saidas.md com src/relatorio.py (P0-P5)


if __name__ == "__main__":
    main()

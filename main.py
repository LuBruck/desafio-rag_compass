"""Executa P0->P5."""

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
    df_resultado, metricas = avaliar(df_gabarito, df_chunks, vetorizador, matriz_chunks)

    print(df_resultado.to_string(index=False, float_format=lambda s: f"{s:.2f}"))
    print()
    for nome, valor in metricas.items():
        print(f"{nome}: {valor:.2f}")


if __name__ == "__main__":
    main()

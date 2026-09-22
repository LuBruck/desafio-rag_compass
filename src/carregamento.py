"""P0 -- leitura de metadados.csv e dos documentos .md do corpus."""

import re

import pandas as pd

from src.config import CORPUS_DIR, METADADOS_CSV


def carregar_documentos() -> pd.DataFrame:
    """Le metadados.csv e o texto completo de cada arquivo .md do corpus.

    Retorna df_docs com as colunas de metadados.csv mais `texto` e `n_palavras`.
    """
    df_docs = pd.read_csv(METADADOS_CSV)

    # ADR-006: arquivos do CSV e da pasta precisam bater nos dois sentidos.
    no_csv = set(df_docs["arquivo"])
    na_pasta = {p.name for p in CORPUS_DIR.glob("*.md")}
    assert no_csv == na_pasta, f"so no CSV: {no_csv - na_pasta}; so na pasta: {na_pasta - no_csv}"

    df_docs["texto"] = [(CORPUS_DIR / a).read_text(encoding="utf-8") for a in df_docs["arquivo"]]
    df_docs["n_palavras"] = df_docs["texto"].map(lambda t: len(re.findall(r"\w+", t)))

    assert len(df_docs) == 12, f"esperados 12 documentos, lidos {len(df_docs)}"
    # Achado A1: o CSV usa "revogada", nao "revogado" como no enunciado.
    assert df_docs["status"].value_counts().to_dict() == {"vigente": 11, "revogada": 1}
    return df_docs

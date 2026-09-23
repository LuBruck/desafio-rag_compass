"""P1 -- divisao de cada documento em chunks por secao (##)."""

import re

import pandas as pd


def gerar_chunks(df_docs: pd.DataFrame) -> pd.DataFrame:
    """Divide o texto de cada documento em um chunk por secao "##".

    Descarta o preambulo (titulo "#" e linha "Empresa: ...").
    Retorna df_chunks com: doc_id, titulo, secao, status, texto, n_palavras.
    """
    linhas = []
    for doc_id, titulo, status, texto in zip(
        df_docs["doc_id"], df_docs["titulo"], df_docs["status"], df_docs["texto"]
    ):
        # "###" nao casa com "^##\s+" (o terceiro "#" nao e espaco), entao
        # subsecoes ficam no chunk da "##" (ADR-007).
        partes = re.split(r"^##\s+(.+?)\s*$", texto, flags=re.MULTILINE)
        # A5: titulo "#" e linha "Empresa:" ficam antes do primeiro "##" e
        # nao sao conteudo de politica -- descarta partes[0].
        for secao, corpo in zip(partes[1::2], partes[2::2]):
            linhas.append(
                {
                    "doc_id": doc_id,
                    "titulo": titulo,
                    # A2: arquivos com \r\n, e sem strip a secao termina com \r.
                    "secao": secao.strip(),
                    "status": status,
                    "texto": corpo.strip(),
                }
            )

    df_chunks = pd.DataFrame(linhas, columns=["doc_id", "titulo", "secao", "status", "texto"])
    df_chunks["n_palavras"] = df_chunks["texto"].map(lambda t: len(re.findall(r"\w+", t)))

    assert (df_chunks["texto"] != "").all(), "ha chunk com texto vazio"
    assert (df_chunks["secao"] != "").all(), "ha chunk com secao vazia"
    assert set(df_chunks["doc_id"]) == set(df_docs["doc_id"]), "algum documento nao gerou chunk"

    return df_chunks

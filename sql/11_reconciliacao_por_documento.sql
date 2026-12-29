-- Cada documento de raw chegou a trusted com o mesmo número de seções?
WITH origem AS (
    SELECT regexp_extract("$path", '/raw/corpus/(.+\.md)$', 1) AS arquivo,
           count_if(regexp_like(linha, '^##\s')) AS secoes
    FROM raw_linhas
    WHERE "$path" LIKE '%/raw/corpus/%.md'
    GROUP BY 1
),
destino AS (
    SELECT d.doc_id, d.arquivo, count(c.secao) AS secoes
    FROM documentos d
    LEFT JOIN chunks c ON c.doc_id = d.doc_id
    GROUP BY d.doc_id, d.arquivo
)
SELECT coalesce(d.doc_id, 'ausente') AS doc_id,
       coalesce(o.arquivo, d.arquivo) AS arquivo,
       coalesce(CAST(o.secoes AS varchar), 'ausente') AS secoes_raw,
       coalesce(CAST(d.secoes AS varchar), 'ausente') AS secoes_trusted,
       CASE WHEN o.secoes = d.secoes THEN 'passou' ELSE 'falhou' END AS resultado
FROM origem o
FULL OUTER JOIN destino d ON d.arquivo = o.arquivo
ORDER BY 2

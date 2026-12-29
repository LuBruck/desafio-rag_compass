-- As tabelas têm a quantidade de registros que a origem em raw indica?
WITH csv AS (
    SELECT regexp_extract(linha, ',(vigente|revogada),([^,]+\.md)\s*$', 1) AS status,
           regexp_extract(linha, ',(vigente|revogada),([^,]+\.md)\s*$', 2) AS arquivo
    FROM raw_linhas
    WHERE "$path" LIKE '%/raw/metadados.csv'
),
corpus AS (
    SELECT regexp_extract("$path", '/raw/corpus/(.+\.md)$', 1) AS arquivo,
           count_if(regexp_like(linha, '^##\s')) AS secoes
    FROM raw_linhas
    WHERE "$path" LIKE '%/raw/corpus/%.md'
    GROUP BY 1
),
origem AS (
    SELECT count(*) AS documentos,
           sum(corpus.secoes) AS secoes,
           sum(CASE WHEN csv.status = 'vigente' THEN corpus.secoes ELSE 0 END) AS vigentes,
           sum(CASE WHEN csv.status = 'revogada' THEN corpus.secoes ELSE 0 END) AS revogadas
    FROM corpus
    LEFT JOIN csv ON csv.arquivo = corpus.arquivo
),
contagens AS (
    SELECT 'documentos' AS item,
           (SELECT documentos FROM origem) AS esperado,
           (SELECT count(*) FROM documentos) AS obtido
    UNION ALL
    SELECT 'chunks', (SELECT secoes FROM origem), (SELECT count(*) FROM chunks)
    UNION ALL
    SELECT 'chunks vigentes',
           (SELECT vigentes FROM origem),
           (SELECT count(*) FROM chunks WHERE status = 'vigente')
    UNION ALL
    SELECT 'chunks revogados',
           (SELECT revogadas FROM origem),
           (SELECT count(*) FROM chunks WHERE status = 'revogada')
)
SELECT item,
       esperado,
       obtido,
       CASE WHEN obtido = esperado THEN 'passou' ELSE 'falhou' END AS resultado
FROM contagens
ORDER BY item

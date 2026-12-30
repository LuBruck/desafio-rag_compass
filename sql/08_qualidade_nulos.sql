-- Alguma coluna tem valor nulo, vazio ou só com espaços?
WITH vazios AS (
    SELECT 'documentos' AS tabela,
           coluna,
           count_if(valor IS NULL OR trim(valor) = '') AS quantidade
    FROM documentos
    CROSS JOIN UNNEST(
        ARRAY['doc_id', 'titulo', 'area_responsavel', 'vigencia_inicio', 'versao', 'status', 'arquivo'],
        ARRAY[doc_id, titulo, area_responsavel, CAST(vigencia_inicio AS varchar), versao, status, arquivo]
    ) AS campos (coluna, valor)
    GROUP BY coluna
    UNION ALL
    SELECT 'chunks',
           coluna,
           count_if(valor IS NULL OR trim(valor) = '')
    FROM chunks
    CROSS JOIN UNNEST(
        ARRAY['doc_id', 'secao', 'texto', 'status'],
        ARRAY[doc_id, secao, texto, status]
    ) AS campos (coluna, valor)
    GROUP BY coluna
)
SELECT tabela,
       coluna,
       quantidade,
       CASE WHEN quantidade = 0 THEN 'passou' ELSE 'falhou' END AS resultado
FROM vazios
ORDER BY tabela, coluna

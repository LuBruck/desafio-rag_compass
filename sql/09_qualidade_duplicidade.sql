-- Algum documento, arquivo ou seção aparece mais de uma vez?
WITH chaves AS (
    SELECT 'documentos' AS tabela,
           'doc_id' AS chave,
           count(*) AS registros,
           count(DISTINCT doc_id) AS distintos
    FROM documentos
    UNION ALL
    SELECT 'documentos', 'arquivo', count(*), count(DISTINCT arquivo)
    FROM documentos
    UNION ALL
    SELECT 'chunks', 'doc_id + secao', sum(repeticoes), count(*)
    FROM (SELECT count(*) AS repeticoes FROM chunks GROUP BY doc_id, secao)
)
SELECT tabela,
       chave,
       registros,
       distintos,
       CASE WHEN registros = distintos THEN 'passou' ELSE 'falhou' END AS resultado
FROM chaves
ORDER BY tabela, chave

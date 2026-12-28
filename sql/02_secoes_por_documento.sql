-- Algum documento ficou sem conteúdo no catálogo?
SELECT d.doc_id,
       d.titulo,
       d.status,
       count(c.secao) AS secoes,
       coalesce(sum(length(c.texto)), 0) AS total_caracteres
FROM documentos d
LEFT JOIN chunks c ON c.doc_id = d.doc_id
GROUP BY d.doc_id, d.titulo, d.status
ORDER BY d.doc_id

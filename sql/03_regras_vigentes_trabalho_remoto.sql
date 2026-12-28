-- O que as regras vigentes dizem sobre trabalho remoto, e quem responde por elas?
SELECT c.doc_id,
       d.titulo,
       d.area_responsavel,
       c.secao,
       c.texto
FROM chunks c
JOIN documentos d ON d.doc_id = c.doc_id
WHERE c.status = 'vigente'
  AND lower(c.texto) LIKE '%remot%'
ORDER BY c.doc_id, c.secao

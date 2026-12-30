-- Qual é o corpus completo? Sem filtrar a partição.
SELECT doc_id, secao, texto
FROM chunks
ORDER BY doc_id, secao

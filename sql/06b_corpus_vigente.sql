-- Qual é o corpus que o assistente pode usar? Filtrando a partição vigente.
SELECT doc_id, secao, texto
FROM chunks
WHERE status = 'vigente'
ORDER BY doc_id, secao

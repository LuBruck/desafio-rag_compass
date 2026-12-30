-- O que já saiu de vigor? Filtrando a partição revogada.
SELECT doc_id, secao, texto
FROM chunks
WHERE status = 'revogada'
ORDER BY doc_id, secao

-- O que diz a POL-005? Sem filtrar a partição.
SELECT secao, texto
FROM chunks
WHERE doc_id = 'POL-005'
ORDER BY secao

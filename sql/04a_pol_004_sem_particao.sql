-- O que diz a POL-004? Sem filtrar a partição.
SELECT secao, texto
FROM chunks
WHERE doc_id = 'POL-004'
ORDER BY secao

-- O que diz a POL-004? Filtrando a partição revogada.
SELECT secao, texto
FROM chunks
WHERE doc_id = 'POL-004' AND status = 'revogada'
ORDER BY secao

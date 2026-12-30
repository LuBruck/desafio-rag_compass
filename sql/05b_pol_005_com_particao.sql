-- O que diz a POL-005? Filtrando a partição vigente, o filtro do assistente.
SELECT secao, texto
FROM chunks
WHERE doc_id = 'POL-005' AND status = 'vigente'
ORDER BY secao

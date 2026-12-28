-- Quantos documentos vigentes cada área mantém, e qual a vigência mais antiga?
SELECT area_responsavel,
       count(*) AS quantidade,
       min(vigencia_inicio) AS vigencia_mais_antiga
FROM documentos
WHERE status = 'vigente'
GROUP BY area_responsavel
ORDER BY quantidade DESC, area_responsavel

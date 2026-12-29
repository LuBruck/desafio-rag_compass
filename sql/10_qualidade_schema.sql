-- As colunas e os tipos do catálogo são os esperados, sem faltar nem sobrar?
WITH esperado (tabela, coluna, tipo) AS (
    VALUES
        ('documentos', 'doc_id', 'varchar'),
        ('documentos', 'titulo', 'varchar'),
        ('documentos', 'area_responsavel', 'varchar'),
        ('documentos', 'vigencia_inicio', 'date'),
        ('documentos', 'versao', 'varchar'),
        ('documentos', 'status', 'varchar'),
        ('documentos', 'arquivo', 'varchar'),
        ('chunks', 'doc_id', 'varchar'),
        ('chunks', 'secao', 'varchar'),
        ('chunks', 'texto', 'varchar'),
        ('chunks', 'status', 'varchar')
),
obtido AS (
    SELECT table_name AS tabela, column_name AS coluna, data_type AS tipo
    FROM information_schema.columns
    WHERE table_schema = 'horizonte_tech'
      AND table_name IN ('documentos', 'chunks')
)
SELECT coalesce(e.tabela, o.tabela) AS tabela,
       coalesce(e.coluna, o.coluna) AS coluna,
       coalesce(e.tipo, 'ausente') AS tipo_esperado,
       coalesce(o.tipo, 'ausente') AS tipo_obtido,
       CASE WHEN e.tipo = o.tipo THEN 'passou' ELSE 'falhou' END AS resultado
FROM esperado e
FULL OUTER JOIN obtido o ON o.tabela = e.tabela AND o.coluna = e.coluna
ORDER BY 1, 2

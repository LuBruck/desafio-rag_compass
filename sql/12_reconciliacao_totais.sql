-- As diferenças de contagem entre raw e trusted são só as esperadas?
WITH linhas AS (
    SELECT "$path" AS caminho,
           "$path" LIKE '%/raw/corpus/%.md' AS de_documento,
           linha
    FROM raw_linhas
),
origem AS (
    SELECT count(DISTINCT caminho) AS arquivos,
           count(DISTINCT CASE WHEN de_documento THEN caminho END) AS documentos,
           count_if(caminho LIKE '%/raw/metadados.csv') AS linhas_csv,
           count_if(de_documento AND regexp_like(linha, '^#\s')) AS preambulos,
           count_if(de_documento AND regexp_like(linha, '^##\s')) AS secoes
    FROM linhas
),
destino AS (
    SELECT registros, vigentes, revogados
    FROM (SELECT count(*) AS registros FROM documentos)
    CROSS JOIN (
        SELECT count_if(status = 'vigente') AS vigentes,
               count_if(status = 'revogada') AS revogados
        FROM chunks
    )
),
conferencias AS (
    SELECT 1 AS ordem, 'arquivos x documentos' AS conferencia, arquivos AS em_raw,
           registros AS em_trusted, 1 AS diferenca_esperada,
           'metadados.csv descreve os documentos e não é um deles' AS explicacao
    FROM origem CROSS JOIN destino
    UNION ALL
    SELECT 2, 'linhas do CSV x documentos', linhas_csv, registros, 1,
           'a primeira linha do CSV é o cabeçalho'
    FROM origem CROSS JOIN destino
    UNION ALL
    SELECT 3, 'documentos .md x documentos', documentos, registros, 0,
           'sem diferença'
    FROM origem CROSS JOIN destino
    UNION ALL
    SELECT 4, 'preâmbulos + seções x chunks', preambulos + secoes, vigentes + revogados, documentos,
           'o preâmbulo de cada documento é descartado'
    FROM origem CROSS JOIN destino
    UNION ALL
    SELECT 5, 'seções x chunks vigentes + revogados', secoes, vigentes + revogados, 0,
           'sem diferença'
    FROM origem CROSS JOIN destino
    UNION ALL
    SELECT 6, 'seções x chunks vigentes', secoes, vigentes, revogados,
           'as seções de documentos revogados ficam na partição revogada'
    FROM origem CROSS JOIN destino
)
SELECT ordem,
       conferencia,
       em_raw,
       em_trusted,
       em_raw - em_trusted AS diferenca,
       diferenca_esperada,
       explicacao,
       CASE WHEN em_raw - em_trusted = diferenca_esperada THEN 'passou' ELSE 'falhou' END AS resultado
FROM conferencias
ORDER BY ordem

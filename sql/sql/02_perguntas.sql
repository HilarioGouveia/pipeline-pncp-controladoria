-- sql/02_perguntas.sql

-- 1. Economia (diferenca nominal e percentual apenas na base comparavel)
SELECT
    SUM(valor_total_estimado) AS valor_estimado_comparavel,
    SUM(valor_total_homologado) AS volume_homologado_comparavel,
    SUM(economia_valor) AS economia_nominal,
    100.0 * SUM(economia_valor) / NULLIF(SUM(valor_total_estimado), 0) AS economia_percentual
FROM fato_item_contratado
WHERE comparavel = 1;

-- 2. Top 10 fornecedores por volume homologado e participacao conjunta no volume total
WITH total_geral AS (
    SELECT SUM(valor_total_homologado) AS vol_total
    FROM fato_item_contratado
),
ranking_fornecedor AS (
    SELECT
        f.ni_fornecedor,
        f.nome_fornecedor,
        f.tipo_pessoa,
        SUM(ft.valor_total_homologado) AS volume_homologado,
        COUNT(*) AS qtd_itens
    FROM fato_item_contratado ft
    JOIN dim_fornecedor f ON f.sk_fornecedor = ft.sk_fornecedor
    GROUP BY f.ni_fornecedor, f.nome_fornecedor, f.tipo_pessoa
    ORDER BY volume_homologado DESC, f.ni_fornecedor ASC
    LIMIT 10
)
SELECT
    r.ni_fornecedor,
    r.nome_fornecedor,
    r.tipo_pessoa,
    r.qtd_itens,
    r.volume_homologado,
    100.0 * r.volume_homologado / NULLIF(t.vol_total, 0) AS participacao_no_volume_pct,
    100.0 * SUM(r.volume_homologado) OVER () / NULLIF(t.vol_total, 0) AS participacao_conjunta_top10_pct
FROM ranking_fornecedor r
CROSS JOIN total_geral t;

-- 3. Modalidades: maior desagio (economia %) e maior volume homologado
SELECT
    m.modalidade_id,
    m.nome_modalidade,
    COUNT(*) AS qtd_itens,
    SUM(ft.valor_total_homologado) AS volume_homologado,
    SUM(CASE WHEN ft.comparavel = 1 THEN ft.valor_total_estimado ELSE 0 END) AS estimado_comparavel,
    SUM(CASE WHEN ft.comparavel = 1 THEN ft.economia_valor ELSE 0 END) AS economia_nominal,
    100.0 * SUM(CASE WHEN ft.comparavel = 1 THEN ft.economia_valor ELSE 0 END)
        / NULLIF(SUM(CASE WHEN ft.comparavel = 1 THEN ft.valor_total_estimado ELSE 0 END), 0) AS economia_percentual
FROM fato_item_contratado ft
JOIN dim_modalidade m ON m.sk_modalidade = ft.sk_modalidade
GROUP BY m.modalidade_id, m.nome_modalidade
ORDER BY volume_homologado DESC;

-- 4. Tempo medio entre publicacao e homologacao por orgao (>= 5 ciclos validos)
SELECT
    o.nome_orgao,
    COUNT(ft.dias_ciclo) AS qtd_ciclos_validos,
    AVG(ft.dias_ciclo)::NUMERIC(10, 1) AS tempo_medio_dias
FROM fato_item_contratado ft
JOIN dim_orgao o ON o.sk_orgao = ft.sk_orgao
WHERE ft.dias_ciclo IS NOT NULL
GROUP BY o.nome_orgao
HAVING COUNT(ft.dias_ciclo) >= 5
ORDER BY tempo_medio_dias DESC, o.nome_orgao ASC;

-- 5. Distribuicao regional (UF e regiao: volume homologado e economia %)
SELECT
    l.regiao,
    l.uf_sigla,
    l.uf_nome,
    COUNT(*) AS qtd_itens,
    SUM(ft.valor_total_homologado) AS volume_homologado,
    100.0 * SUM(CASE WHEN ft.comparavel = 1 THEN ft.economia_valor ELSE 0 END)
        / NULLIF(SUM(CASE WHEN ft.comparavel = 1 THEN ft.valor_total_estimado ELSE 0 END), 0) AS economia_percentual
FROM fato_item_contratado ft
JOIN dim_localidade l ON l.sk_localidade = ft.sk_localidade
GROUP BY l.regiao, l.uf_sigla, l.uf_nome
ORDER BY volume_homologado DESC, l.uf_sigla ASC;

-- 6. Perfil do gasto (Bens, Servicos e Obras e engenharia)
WITH total_vol AS (
    SELECT SUM(valor_total_homologado) AS vol_total
    FROM fato_item_contratado
)
SELECT
    ft.perfil_gasto,
    COUNT(*) AS qtd_itens,
    SUM(ft.valor_total_homologado) AS volume_homologado,
    100.0 * SUM(ft.valor_total_homologado) / NULLIF(t.vol_total, 0) AS participacao_volume_pct
FROM fato_item_contratado ft
CROSS JOIN total_vol t
GROUP BY ft.perfil_gasto, t.vol_total
ORDER BY volume_homologado DESC;
-- Exporta uma linha por item da fato, enriquecida com as dimensoes.
-- Mantem o detalhe necessario aos filtros e medidas dos dashboards.
SELECT
    ft.numero_controle_pncp,
    ft.numero_item,
    ft.sk_orgao,
    ft.sk_fornecedor,
    ft.sk_modalidade,
    ft.sk_localidade,
    ft.data_publicacao,
    ft.data_homologacao,
    ft.descricao_item,
    ft.perfil_gasto,
    ft.quantidade,
    ft.valor_unitario_estimado,
    ft.valor_total_estimado,
    ft.valor_unitario_homologado,
    ft.valor_total_homologado,
    ft.comparavel,
    ft.economia_valor,
    ft.dias_ciclo,
    o.cnpj_orgao,
    o.nome_orgao,
    o.poder,
    f.ni_fornecedor,
    f.nome_fornecedor,
    f.tipo_pessoa,
    f.porte,
    m.modalidade_id,
    m.nome_modalidade,
    l.uf_sigla,
    l.uf_nome,
    l.regiao
FROM fato_item_contratado AS ft
JOIN dim_orgao AS o ON o.sk_orgao = ft.sk_orgao
JOIN dim_fornecedor AS f ON f.sk_fornecedor = ft.sk_fornecedor
JOIN dim_modalidade AS m ON m.sk_modalidade = ft.sk_modalidade
JOIN dim_localidade AS l ON l.sk_localidade = ft.sk_localidade
ORDER BY ft.numero_controle_pncp, ft.numero_item;

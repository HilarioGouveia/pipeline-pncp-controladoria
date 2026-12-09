let
    Arquivo = Csv.Document(
        File.Contents(BasePath & "base_analitica.csv"),
        [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]
    ),
    Cabecalhos = Table.PromoteHeaders(Arquivo, [PromoteAllScalars = true]),
    Tipos = Table.TransformColumnTypes(
        Cabecalhos,
        {
            {"numero_item", Int64.Type},
            {"sk_orgao", Int64.Type},
            {"sk_fornecedor", Int64.Type},
            {"sk_modalidade", Int64.Type},
            {"sk_localidade", Int64.Type},
            {"data_publicacao", type date},
            {"data_homologacao", type date},
            {"quantidade", type number},
            {"valor_unitario_estimado", type number},
            {"valor_total_estimado", type number},
            {"valor_unitario_homologado", type number},
            {"valor_total_homologado", type number},
            {"economia_valor", type number},
            {"dias_ciclo", Int64.Type},
            {"comparavel", Int64.Type}
        },
        "en-US"
    )
in
    Tipos

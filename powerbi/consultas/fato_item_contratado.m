let
    Banco = PostgreSQL.Database("localhost:5434", "pncp_controladoria"),
    Tabela = Banco{[Schema = "public", Item = "fato_item_contratado"]}[Data]
in
    Tabela

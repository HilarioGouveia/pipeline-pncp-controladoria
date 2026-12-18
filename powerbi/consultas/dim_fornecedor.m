let
    Banco = PostgreSQL.Database("localhost:5434", "pncp_controladoria"),
    Tabela = Banco{[Schema = "public", Item = "dim_fornecedor"]}[Data]
in
    Tabela

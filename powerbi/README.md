# Dashboard Power BI

O relatório e o Streamlit local usam o mesmo arquivo `data/processed/base_analitica.csv`. Depois de pseudonimizar identificadores de PF e carregar o Star Schema, o ETL exporta o CSV do PostgreSQL, uma linha por item com as dimensões necessárias aos filtros. No Streamlit Cloud, o app gera a mesma estrutura a partir dos CSVs brutos enviados, pois não acessa o PostgreSQL local.

## Criar o relatório no Power BI Desktop

1. Execute `uv run python -m src.carregar` para carregar o Star Schema e exportar a base do PostgreSQL. O `.env` precisa conter as credenciais do banco e `PNCP_HMAC_KEY`.
2. No Power BI Desktop, crie o parâmetro de texto `BasePath` com a pasta `data/processed/`, incluindo a barra final. Por exemplo: `D:\Projects\pipeline-pncp\data\processed\`.
3. Em **Obter dados > Consulta em branco > Editor avançado**, cole o conteúdo de `consultas/BaseAnalitica.m`. Renomeie a consulta para `base_analitica`.
4. Importe `tema.json` em **Exibir > Temas > Procurar temas**.
5. Crie a tabela de datas usando `Calendario.dax`. Marque `Calendario` como tabela de datas, ordene `Nome do Mes` por `Numero do Mes` e `Ano-Mes` por `Ano-Mes Num`.
6. Relacione `Calendario[Date]` (1) a `base_analitica[data_publicacao]` (*), com filtro unidirecional. O relacionamento com `data_homologacao` é opcional e inativo.
7. Crie as oito medidas de `medidas.dax` em uma tabela dedicada. Formate valores como moeda BRL, percentuais como `0.00%` e ciclo como `0.0`.
8. Monte as páginas e visuais conforme `visuais.json`. A página Visão geral deve conter os filtros de data, região, perfil do gasto e modalidade.
9. Salve o arquivo como `powerbi/dashboard.pbix` e escolha **Importar** para armazenar os dados no relatório.

## Paridade com o Streamlit

Ambos usam os mesmos registros e campos da tabela `base_analitica`; não conecte o Power BI ao banco em DirectQuery. Os cartões, filtros e visualizações devem seguir as definições de `visuais.json`. Sem filtros, a conferência esperada é: 6.126 itens, volume homologado de R$ 8.044.498.805,74, estimado comparável de R$ 6.867.663.469,91, economia de R$ 992.861.686,95 (14,46%), 89,08% de itens comparáveis e ciclo médio de 48,1 dias.

O Power BI Desktop não está instalado neste ambiente. Por isso, o modelo de consulta, calendário, medidas, tema e especificação dos visuais estão prontos, mas a gravação e inspeção final do `.pbix` precisa ser feita no Desktop.

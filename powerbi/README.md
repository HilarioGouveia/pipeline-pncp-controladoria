# Dashboard Power BI

O Power BI Desktop importa diretamente do PostgreSQL as quatro dimensões e a tabela fato do Star Schema. Use **Importar** (não DirectQuery). Depois de carregar e salvar, os dados ficam armazenados no `dashboard.pbix`, que pode ser aberto para consulta sem o PostgreSQL. O banco é necessário para atualizar os dados. O arquivo `data/processed/base_analitica.csv` é destinado ao Streamlit local/Cloud.

## Fonte e modo de armazenamento

1. Inicie o PostgreSQL do projeto e execute `uv run python -m src.carregar` para gerar/carregar o Star Schema.
2. No Power BI Desktop, selecione **Obter dados > PostgreSQL database**. Informe o host e database definidos no `.env` (por padrão, `localhost:5434` e `pncp_controladoria`). Configure as credenciais do banco no diálogo do Power BI; não copie segredos para os arquivos do projeto.
3. No Navegador, selecione `fato_item_contratado`, `dim_orgao`, `dim_fornecedor`, `dim_modalidade` e `dim_localidade`, então escolha **Importar** e carregue as tabelas.
4. Alternativamente, crie cinco consultas em branco usando os arquivos M em `consultas/` pelo **Editor Avançado**. Ajuste host/porta/database nas consultas antes de aplicar. As credenciais continuam sendo gerenciadas nas configurações da fonte de dados do Power BI.
5. Crie os relacionamentos abaixo, todos ativos, cardinalidade **Um para muitos (1:*)**, direção de filtro única da dimensão para a fato:

| Dimensão (1) | Fato (*) |
| --- | --- |
| `dim_orgao[sk_orgao]` | `fato_item_contratado[sk_orgao]` |
| `dim_fornecedor[sk_fornecedor]` | `fato_item_contratado[sk_fornecedor]` |
| `dim_modalidade[sk_modalidade]` | `fato_item_contratado[sk_modalidade]` |
| `dim_localidade[sk_localidade]` | `fato_item_contratado[sk_localidade]` |

6. Crie a tabela calculada usando `Calendario.dax`, marque-a como tabela de datas e relacione `Calendario[Date]` (1) a `fato_item_contratado[data_publicacao]` (*), ativa e unidirecional. Ordene `Nome do Mes` por `Numero do Mes` e `Ano-Mes` por `Ano-Mes Num`. Se necessário analisar homologação por data, crie também relação inativa com `data_homologacao`.
7. Crie as medidas de `medidas.dax`. A medida de concentração usa `dim_fornecedor[ni_fornecedor]`; os filtros e eixos categóricos devem vir das dimensões (`regiao`/`uf_sigla`, `nome_modalidade`, `perfil_gasto` da fato, e atributos da dimensão correspondente).
8. Monte as páginas e visuais definidos em `visuais.json`, usando os campos da fato e dimensões. Importe `tema.json` em **Exibir > Temas > Procurar temas**. O tema usa o padrão escuro corporativo do Acreditaí: fundo `#07111F`, superfícies `#0F172A`/`#111C31`, texto claro e acentos azul-ciano (`#2563EB`/`#38BDF8`), com verde, âmbar, vermelho e roxo para séries e estados.
9. Salve como `powerbi/dashboard.pbix` com o armazenamento em **Importar**.

## Paridade com o Streamlit

O Streamlit consome a exportação `base_analitica.csv`; o Power BI consome as tabelas do mesmo Star Schema PostgreSQL. As duas saídas partem dos mesmos registros transformados e regras de negócio. Sem filtros, a conferência esperada é: 6.126 itens, volume homologado de R$ 8.044.498.805,74, estimado comparável de R$ 6.867.663.469,91, economia de R$ 992.861.686,95 (14,46%), 89,08% de itens comparáveis e ciclo médio de 48,1 dias.

O PBIX existente precisa ser atualizado no Power BI Desktop para trocar a fonte anterior em CSV pelas cinco tabelas PostgreSQL, criar as relações e a tabela Calendário conforme os passos acima e salvar novamente. Os arquivos de consulta e DAX deste diretório descrevem o modelo esperado; editar documentação não altera o modelo binário do PBIX.

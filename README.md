# Pipeline ETL e Análise de Contratações Públicas Federais (PNCP 2025)

**Dashboard online:** [Abrir no Streamlit Cloud](https://pipeline-pncp-controladoria.streamlit.app/) · **Código-fonte:** [GitHub](https://github.com/HilarioGouveia/pipeline-pncp-controladoria)

## 1. Contextualização e Objetivo
Solução de engenharia e análise de dados desenvolvida para apoiar uma Controladoria no acompanhamento de contratações públicas federais publicadas no **Portal Nacional de Contratações Públicas (PNCP)** entre **02/01/2025 e 31/12/2025**.

O projeto transforma três bases brutas com inconsistências estruturais (`compras.csv`, `itens.csv` e `resultados.csv`) em um **Star Schema** no PostgreSQL (`pncp_controladoria`), permitindo responder às seis perguntas de negócio da Controladoria via **SQL**, **Power BI** e **Streamlit** com total paridade de cálculo.

### Tecnologias Utilizadas
* **Linguagem e ETL:** Python 3.11+, Pandas
* **Banco de Dados e Modelagem:** PostgreSQL, `psycopg2-binary`, SQL (DDL/DML e consultas analíticas)
* **Visualização e BI:** Power BI Desktop (modo Importação + DAX) e Streamlit (Streamlit Community Cloud)
* **Segurança e Privacidade (LGPD):** Pseudonimização determinística via `HMAC-SHA256` (`hmac` + `hashlib`)
* **Containerização e Orquestração (Diferenciais 5.4):** Docker e Apache Airflow

---

## 2. Arquitetura e Modelo Dimensional

### Fluxo de Dados e Paridade Analítica

```mermaid
flowchart LR
    A["CSVs brutos<br/>data/raw/"] --> B["Higienização<br/>src/limpeza.py"]
    B --> C["Transformação, regras e HMAC<br/>src/montar_tabelas.py"]
    M["Execução manual<br/>uv run python -m src.carregar"] --> D
    N["Airflow opcional<br/>DAG chama src.carregar"] --> D
    C --> D["Preparação das tabelas intermediárias<br/>data/processed/"]
    C -->|Itens inválidos e motivos| G
    D --> E["sql/01_criar_banco.sql<br/>criação do Star Schema"]
    E --> F["Carga transacional<br/>dimensões e fato"]
    F --> G["Validação<br/>contagens, chaves duplicadas, FKs e rejeitados"]
    G --> H["PostgreSQL<br/>pncp_controladoria"]
    H --> I["Consultas SQL<br/>sql/02_perguntas.sql"]
    H --> J["Exportação<br/>data/processed/base_analitica.csv"]
    H --> K["Power BI Desktop<br/>PostgreSQL · Import · 5 tabelas + Calendário DAX"]
    J --> L["Streamlit<br/>CSV · filtros + métricas"]
    O["Streamlit Cloud<br/>ETL local ou upload dos CSVs"] --> L
```

Na execução manual, `uv run python -m src.carregar` executa a preparação, aplica o DDL de `sql/01_criar_banco.sql`, carrega as dimensões e a fato em transação e confere os resultados. A DAG opcional do Airflow chama o mesmo ETL dentro do container. A validação confere contagens esperadas; as restrições `UNIQUE` e PK impedem chaves duplicadas, as FKs verificam a integridade referencial, e `montar_tabelas.py` registra os itens rejeitados por regra de negócio. Depois da carga, `base_analitica.csv` é exportada para uso do Streamlit local/Cloud. O Power BI conecta-se diretamente às cinco tabelas do PostgreSQL em modo Importar; o modelo importado fica dentro do PBIX e pode ser aberto sem o banco, embora uma atualização dos dados exija a conexão.

### Modelo Estrela (Star Schema)
O banco `pncp_controladoria` segue a modelagem dimensional com uma tabela fato na granularidade de **item válido** (`numero_controle_pncp + numero_item`) e quatro dimensões, além de uma tabela **Calendário** dinâmica em DAX no Power BI:

* **`fato_item_contratado`**: `sk_fato` (PK `IDENTITY`), `numero_controle_pncp`, `numero_item` (`UNIQUE` composto), FKs (`sk_orgao`, `sk_fornecedor`, `sk_modalidade`, `sk_localidade`), `data_publicacao`, `data_homologacao`, `descricao_item`, `perfil_gasto`, `quantidade`, `valor_unitario_estimado`, `valor_total_estimado`, `valor_unitario_homologado`, `valor_total_homologado`, `comparavel`, `economia_valor`, `dias_ciclo`.
* **`dim_orgao`**: `sk_orgao` (PK), `cnpj_orgao` (`UNIQUE`), `nome_orgao`, `poder` (`Executivo`, `Legislativo`, `Judiciário`, `Não informado`).
* **`dim_fornecedor`**: `sk_fornecedor` (PK), `ni_fornecedor` (`UNIQUE`), `nome_fornecedor`, `tipo_pessoa` (`PJ`, `PF`, `PE`), `porte`.
* **`dim_modalidade`**: `sk_modalidade` (PK), `modalidade_id` (`UNIQUE`), `nome_modalidade`.
* **`dim_localidade`**: `sk_localidade` (PK), `uf_sigla` (`UNIQUE`), `uf_nome`, `regiao`.
* **Integridade Referencial (`sk = -1`)**: Registros sem correspondência apontam para a linha sentinela `sk = -1` (*Não informado*) em cada dimensão.

---

## 3. Estrutura de Pastas

```text
├── airflow/
│   └── dags/
│       └── pncp_etl_dag.py       # DAG Airflow para execução do pipeline ETL
├── app/
│   └── streamlit_app.py          # Painel interativo publicado no Streamlit Community Cloud
├── .streamlit/
│   ├── config.toml               # Tema visual do Streamlit
│   └── secrets.example.toml      # Modelo de segredo para publicação
├── data/
│   ├── raw/                      # compras.csv, itens.csv e resultados.csv (inalterados)
│   └── processed/                # Tabelas intermediárias e CSV analítico do Streamlit
├── powerbi/
│   ├── consultas/                 # Power Query M para importar as 5 tabelas do PostgreSQL
│   ├── medidas.dax               # Oito medidas requeridas
│   └── visuais.json               # Especificação das páginas e visuais
├── sql/
│   ├── 01_criar_banco.sql        # DDL do Star Schema e restrições (PK/FK/UNIQUE/CHECK)
│   └── sql/02_perguntas.sql      # Consultas SQL das 6 perguntas de negócio
├── src/
│   ├── __init__.py
│   ├── banco.py                  # Conexão psycopg2, execução de scripts e carga em lote
│   ├── carregar.py               # Orquestração Full Load transacional e conferência
│   ├── config.py                 # Leitura de variáveis de ambiente (.env) e caminhos
│   ├── limpeza.py                # Funções puras de higienização de texto, documentos, valores e datas
│   ├── metricas.py               # Regras de agregação compartilhadas para paridade no Streamlit
│   └── montar_tabelas.py         # Regras de negócio, rejeições, pseudonimização e Star Schema
├── env.example                   # Modelo de variáveis de ambiente (sem credenciais)
├── .gitignore
├── Dockerfile                    # Containerização do pipeline ETL
├── docker-compose.yml             # ETL, Streamlit e Airflow usando PostgreSQL externo
├── requirements.txt
└── README.md
```

---

## 4. Inconsistências Identificadas, Tratamentos e Regras de Negócio

### Higienização Aplicada (`src/limpeza.py`)
1. **Textos e Codificação:** Remoção de caracteres invisíveis de largura zero, correção de mojibake UTF-8/Latin-1 (`AquisiÃ§Ã£o` $\rightarrow$ `Aquisição`), normalização de espaços e padronização em caixa alta (`padronizar_nome`).
2. **Nulos Disfarçados:** Conversão de `N/A`, `NULL`, `NONE`, `NAN`, `-`, `SEM INFORMAÇÃO`, `NÃO SE APLICA` (e `"0"` exclusivamente em campos textuais) para `None` (`NULL` no banco).
3. **Documentos:** Remoção de máscaras e recomposição de zeros à esquerda para `PJ` (14 dígitos) e `PF` (11 dígitos), preservando códigos alfanuméricos de fornecedores estrangeiros (`PE`).
4. **Valores Numéricos:** Tratamento de `R$`, espaços, negativos entre parênteses (`(1.500,00)` $\rightarrow$ `-1500.00`) e separadores decimais/milhar conforme a regra da base (símbolo isolado como decimal; repetido como milhar; quando ambos presentes, o último como decimal).
5. **Datas e Cronologia:** Parsing de múltiplos formatos (`%Y-%m-%d`, `%d/%m/%Y`, `%d-%m-%Y`, `%d.%m.%Y`, `%Y/%m/%d`, `%Y%m%d`) com janela válida entre 2000 e 2030. Homologações anteriores à publicação têm `data_homologacao` e `dias_ciclo` anulados sem descartar o item da fato.

### Regras de Negócio e Auditoria de Rejeições (`src/montar_tabelas.py`)
* **Seleção de Vencedor:** Descarte prévio dos resultados com `data_cancelamento` preenchida; ordenação por `ordem_classificacao_srp` (ausente = `1`) e desempate pelo menor `sequencial_resultado` numérico.
* **Itens Elegíveis vs. Rejeitados:** Dos **7.077** itens brutos, **852** não possuem resultado elegível e **6.225** avançam para validação de valores. Destes, **99** itens são rejeitados pelo primeiro motivo identificado na ordem obrigatória:
  * Quantidade inválida ($\le 0$ ou ausente): **1**
  * Preço unitário estimado inválido ($\le 0$ ou ausente): **23**
  * Preço unitário homologado inválido ($\le 0$ ou ausente): **6**
  * Orçamento sigiloso: **0**
  * Total estimado $< \text{R\$ } 1,00$: **59**
  * Total homologado $> 1.000\times$ o total estimado: **7**
  * Qualquer total $> \text{R\$ } 1\text{ trilhão}$: **3**
* **Comparabilidade e Economia:** Itens fora de Credenciamento (`modalidade_id != 12`) com razão $\text{homologado}/\text{estimado} \in [0,1; 10]$ recebem `comparavel = 1` e têm `economia_valor = valor_total_estimado - valor_total_homologado` (preservando deságios negativos); os demais recebem `comparavel = 0` e `economia_valor = NULL`.
* **Perfil do Gasto:** Classificação via limites de palavra (`\b`) para `obra`, `obras`, `construção`/`construcao`, `reforma` e `engenharia` na descrição do item ou objeto da compra com prioridade sobre `material_ou_servico` (`Material` $\rightarrow$ `Bens`, `Serviço` $\rightarrow$ `Serviços`).

### Segurança e Privacidade (LGPD)
Para evitar a exposição de CPFs e nomes de pessoas físicas nos dados analíticos, os fornecedores com `tipo_pessoa = 'PF'` são pseudonimizados antes da carga por meio de **`HMAC-SHA256`**. A chave `PNCP_HMAC_KEY` é obrigatória e fica no `.env` local ou nos Secrets do Streamlit Cloud; o ETL falha se ela não estiver configurada. `nome_fornecedor` de PF é substituído por `"Pessoa física"`. O identificador pseudonimizado continua sendo dado pessoal e a chave nunca deve ser versionada. A exportação `data/processed/base_analitica.csv`, usada pelo Streamlit, é validada antes de alimentar o app; o Power BI importa as tabelas do mesmo Star Schema.

---

## 5. Resultados de Conferência (Prova Real)

| Indicador de Conferência | Referência | Obtido no Pipeline | Status |
| :--- | :---: | :---: | :---: |
| Registros brutos (`compras` / `itens` / `resultados`) | 2.042 / 7.077 / 15.896 | 2.042 / 7.077 / 15.896 | OK |
| Itens sem resultado / com resultado elegível | 852 / 6.225 | 852 / 6.225 | OK |
| Itens rejeitados / itens válidos na fato | 99 / 6.126 | 99 / 6.126 | OK |
| Contratações distintas / órgãos (CNPJ) | 1.962 / 363 | 1.962 / 363 | OK |
| Fornecedores / modalidades / UFs | 2.652 / 7 / 27 | 2.652 / 7 / 27 | OK |
| Itens comparáveis / não comparáveis | 5.457 / 669 | 5.457 / 669 | OK |
| Volume homologado total | R$ 8.044.498.805,74 | R$ 8.044.498.805,74 | OK |
| Estimado total (todos os itens válidos) | R$ 32.629.639.732,13 | R$ 32.629.639.732,13 | OK |
| Estimado dos itens comparáveis | R$ 6.867.663.469,91 | R$ 6.867.663.469,91 | OK |
| Economia nominal / percentual dos comparáveis | R$ 992.861.686,95 / 14,46% | R$ 992.861.686,95 / 14,46% | OK |
| Itens comparáveis com economia negativa | 27 | 27 | OK |
| Itens com ciclo válido / sem ciclo | 5.896 / 230 | 5.896 / 230 | OK |
| Ciclo médio / ciclo máximo | 48,1 / 611 dias | 48,1 / 611 dias | OK |
| Perfil: Obras e engenharia / Serviços / Bens (% volume) | 60,8% / 36,6% / 2,6% | 60,8% / 36,6% / 2,6% | OK |

---

## 6. Como Executar a Solução

### 1. Configuração do Ambiente
No PowerShell, na raiz do projeto:
```powershell
uv sync --locked
Copy-Item env.example .env       # só na primeira configuração
```

Configure `POSTGRES_HOST`, `POSTGRES_PORT`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DATABASE` e `PNCP_HMAC_KEY` em `.env`. A instância PostgreSQL 17 Alpine existente no Docker Desktop publica a porta `5434`; o database `pncp_controladoria` e a role dedicada `pncp_user` já foram criados para este projeto. A instância mantém seu volume atual, sem uma segunda instância PostgreSQL.

### 2. Inicialização do PostgreSQL no Docker
Antes da carga manual, confirme no Docker Desktop que o container `saas_postgres` está em execução. Se estiver parado, inicie-o no PowerShell:
```powershell
docker start saas_postgres
```
O banco do projeto deve responder em `127.0.0.1:5434`, conforme o `.env`. O Airflow não é necessário para executar a carga manual; inicie-o apenas se quiser orquestrar a DAG.

### 3. Transformação e Carga
```powershell
# Transforma os CSVs brutos, carrega o PostgreSQL e exporta
# data/processed/base_analitica.csv do Star Schema
uv run python -m src.carregar
```

### 4. Consultas SQL, Power BI e Streamlit
* **Consultas SQL:** Execute `sql/02_perguntas.sql` no banco `pncp_controladoria` para auditar as 6 perguntas de negócio.
* **Power BI:** Importe as cinco tabelas do PostgreSQL em modo Importação. Crie as quatro relações dimensão-fato e a tabela Calendário DAX. O Power Query, calendário, oito medidas, tema e mapa dos visuais estão em `powerbi/`; o procedimento está em `powerbi/README.md`. O CSV analítico não é fonte do PBIX.
* **Streamlit local:**
  ```bash
  uv run streamlit run app/streamlit_app.py
  ```
  O app lê `data/processed/base_analitica.csv` e oferece os filtros de data, região, perfil e modalidade. Se a base estiver ausente e os três CSVs brutos existirem em `data/raw/`, o app executa a transformação Python para gerá-la. Para atualizar a base canônica a partir do PostgreSQL, execute `uv run python -m src.carregar`; o comando transforma os CSVs, carrega o Star Schema e exporta a base detalhada do banco.

### 5. Execução via Docker (Opcional 5.4)
O Docker reutiliza o PostgreSQL existente pelo host `host.docker.internal:5434`:
```powershell
docker compose --profile pipeline run --rm etl
docker compose up --build streamlit
```
Abra `http://localhost:8502` para o dashboard.

### 6. Airflow (Opcional 5.4)
```powershell
docker compose --profile airflow up --build airflow
```
Com o PostgreSQL ativo, os CSVs brutos em `data/raw/` e as variáveis de conexão e HMAC no `.env`, abra `http://localhost:8080` e dispare a DAG `pncp_controladoria_etl` pela interface. Ela é executada sob demanda (`schedule=None`) e chama `python -m src.carregar`, o mesmo ETL do comando manual da seção 3. Ao concluir, o Star Schema é carregado em `pncp_controladoria` e `base_analitica.csv` fica disponível em `data/processed/` no host. Os metadados do Airflow usam o banco PostgreSQL separado `airflow_metadata`; configure `AIRFLOW__DATABASE__SQL_ALCHEMY_CONN` e uma chave persistente `AIRFLOW__CORE__FERNET_KEY` no `.env` local.

### 7. Streamlit Community Cloud (Opcional 5.4)
O código pode ficar em repositório público; os CSVs brutos e processados são ignorados pelo Git. Se `base_analitica.csv` não estiver disponível no app, execute o ETL localmente com `uv run python -m src.carregar` e envie `data/processed/base_analitica.csv` pelo formulário do Streamlit. O arquivo fica disponível durante a sessão ativa e não é gravado no repositório. Configure `PNCP_HMAC_KEY` em **App settings > Secrets**, usando `.streamlit/secrets.example.toml` como formato. Nunca envie `.env` ou a chave HMAC ao repositório público.

---

## 8. Principais Conclusões e Melhorias Futuras
* **Concentração por Perfil de Gasto:** Embora **Bens** represente a maioria em quantidade de itens (3.310 itens), **Obras e engenharia** concentra **60,8%** de todo o volume homologado (R$ 4,89 bilhões), exigindo maior rigor de auditoria em orçamentos-base e prazos.
* **Deságio Médio:** Nos 5.457 itens comparáveis, observou-se deságio agregado de **14,46%** (R$ 992,86 milhões), com apenas **27** itens homologados acima do valor estimado.
* **Celeridade Administrativa:** O tempo médio entre publicação e homologação foi de **48,1 dias**, com amplitude de 0 a 611 dias e 230 itens sem ciclo válido devido a datas ausentes ou invertidas na origem.
* **Melhorias Futuras:** Ingestão incremental diretamente da API oficial do PNCP, testes automatizados com `pytest` integrados ao GitHub Actions e camada de alerta automático para sobrepreço ou outliers de prazo.

---

## 9. Links do Projeto
* **Repositório GitHub:** `<inserir-link-do-repositorio>`
* **Vídeo de Apresentação:** `<inserir-link-do-video>`
* **Painel Streamlit Community Cloud:** `<inserir-link-do-app-streamlit>`
* **Ferramenta de Gestão (opcional):** `<inserir-link-se-utilizada>`
```

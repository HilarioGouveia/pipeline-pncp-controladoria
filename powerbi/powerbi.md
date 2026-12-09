Seguem as fórmulas DAX para a tabela de medidas dedicada no Power BI, além da tabela **Calendário** dinâmica exigida na seção 4.5, alinhadas às regras do projeto para manter paridade com o SQL e o Streamlit.

---

### 1. Tabela Calendário Dinâmica (DAX)

Crie uma nova tabela calculada (`Modelagem > Nova Tabela`) e marque-a como **Tabela de datas** usando a coluna `Data`:

```dax
Calendario =
VAR _MinData = MIN(fato_item_contratado[data_publicacao])
VAR _MaxData = MAX(fato_item_contratado[data_publicacao])
RETURN
ADDCOLUMNS(
    CALENDAR(_MinData, _MaxData),
    "Ano", YEAR([Date]),
    "Numero do Mes", MONTH([Date]),
    "Nome do Mes", FORMAT([Date], "MMMM", "pt-BR"),
    "Ano-Mes", FORMAT([Date], "YYYY-MM"),
    "Ano-Mes Num", YEAR([Date]) * 100 + MONTH([Date])
)

```

* Ordene `Nome do Mes` pela coluna `Numero do Mes` e `Ano-Mes` pela coluna `Ano-Mes Num` para garantir ordem cronológica nos visuais.


* Crie o relacionamento `1:N` (filtro da dimensão para a fato) entre `Calendario[Date]` e `fato_item_contratado[data_publicacao]`.



---

### 2. As 8 Medidas DAX Obrigatórias

Crie uma tabela vazia (ex.: `_Medidas`) e adicione as medidas abaixo:

#### 1) Valor Estimado Comparável

```dax
Valor Estimado Comparavel =
CALCULATE(
    SUM(fato_item_contratado[valor_total_estimado]),
    fato_item_contratado[comparavel] = 1
)

```

*(Formatação sugerida: Moeda `R$ #,##0.00`)*

#### 2) Volume Homologado

```dax
Volume Homologado =
SUM(fato_item_contratado[valor_total_homologado])

```

*(Formatação sugerida: Moeda `R$ #,##0.00`)*

#### 3) Economia (R$)

```dax
Economia (R$) =
VAR _QtdComparaveis =
    CALCULATE(
        COUNTROWS(fato_item_contratado),
        fato_item_contratado[comparavel] = 1
    )
RETURN
IF(
    _QtdComparaveis > 0,
    CALCULATE(
        SUM(fato_item_contratado[economia_valor]),
        fato_item_contratado[comparavel] = 1
    ),
    BLANK()
)

```

*(Formatação sugerida: Moeda `R$ #,##0.00` — retorna `BLANK()` quando não há itens comparáveis no contexto)*

#### 4) Economia (%)

```dax
Economia (%) =
DIVIDE(
    [Economia (R$)],
    [Valor Estimado Comparavel]
)

```

*(Formatação sugerida: Percentual `0.00%` — `DIVIDE` já devolve `BLANK()` quando o denominador é zero ou vazio)*

#### 5) Percentual de Itens Comparáveis

```dax
Percentual de Itens Comparaveis =
VAR _TotalItens = COUNTROWS(fato_item_contratado)
VAR _ItensComparaveis =
    CALCULATE(
        COUNTROWS(fato_item_contratado),
        fato_item_contratado[comparavel] = 1
    )
RETURN
DIVIDE(_ItensComparaveis, _TotalItens)

```

*(Formatação sugerida: Percentual `0.00%`)*

#### 6) Participação no Volume (%)

```dax
Participacao no Volume (%) =
DIVIDE(
    [Volume Homologado],
    CALCULATE(
        [Volume Homologado],
        REMOVEFILTERS(fato_item_contratado[perfil_gasto])
    )
)

```

*(Formatação sugerida: Percentual `0.0%` ou `0.00%` — mantém os demais filtros ativos e remove apenas o filtro da categoria analisada; ajuste a coluna em `REMOVEFILTERS` se usar a medida em outra tabela visual)*

#### 7) Concentração Top 10 (%)

```dax
Concentracao Top 10 (%) =
VAR _VolumeTotal = [Volume Homologado]
VAR _Top10Fornecedores =
    TOPN(
        10,
        SUMMARIZE(
            FILTER(
                fato_item_contratado,
                NOT ISBLANK(fato_item_contratado[sk_fornecedor])
            ),
            dim_fornecedor[sk_fornecedor],
            dim_fornecedor[ni_fornecedor],
            "_VolFornecedor", CALCULATE(SUM(fato_item_contratado[valor_total_homologado]))
        ),
        [_VolFornecedor], DESC,
        dim_fornecedor[ni_fornecedor], ASC
    )
VAR _VolumeTop10 =
    SUMX(_Top10Fornecedores, [_VolFornecedor])
RETURN
DIVIDE(_VolumeTop10, _VolumeTotal)

```

*(Formatação sugerida: Percentual `0.00%` — ordena por volume decrescente e usa `ni_fornecedor` em ordem crescente como desempate, preservando os filtros externos)*

#### 8) Tempo Médio do Ciclo

```dax
Tempo Medio do Ciclo =
AVERAGE(fato_item_contratado[dias_ciclo])

```

*(Formatação sugerida: Decimal `0.0` — `AVERAGE` ignora automaticamente valores `BLANK()`, e no visual por órgão basta aplicar o filtro `Count of dias_ciclo >= 5`)*

---

### Dica Rápida de Conferência no Power BI

Sem filtros aplicados, os cartões devem exibir exatamente os números da prova real: **R$ 8.044.498.805,74** de volume homologado, **R$ 6.867.663.469,91** de estimado comparável, **R$ 992.861.686,95** de economia nominal, **14,46%** de economia percentual, **89,08%** de itens comparáveis (`5.457 / 6.126`) e **48,1** dias de ciclo médio.

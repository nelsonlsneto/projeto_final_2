# Especificação Técnica
## Radar de Expansão para Rede de Escolas de Idiomas

---

# 1. Objetivo

Construir uma plataforma de inteligência territorial baseada em dados públicos para identificar municípios com maior potencial para expansão de uma rede de escolas de idiomas.

A solução será construída utilizando arquitetura Lakehouse com camadas Bronze, Silver e Gold.

---

# 2. Arquitetura

Fluxo de dados:

```mermaid
flowchart LR
    subgraph fontes["APIs públicas"]
        IBGE["IBGE<br/>Localidades e SIDRA 6579, 5938 e 7060<br/>Pesquisa 38 (PIB per capita)"]
        BCB["Banco Central<br/>SGS 432 e 10813"]
    end

    subgraph supabase["Supabase PostgreSQL"]
        BRZ["bronze schema<br/>JSON original em jsonb<br/>bronze_localidades, bronze_populacao,<br/>bronze_pib, bronze_macroeconomia"]
        SLV["silver schema<br/>modelo estrela<br/>4 dimensões + 2 fatos"]
        GLD["gold schema<br/>indicadores_municipio,<br/>ranking_expansao, contexto_macro"]
    end

    APP["Dashboard Streamlit<br/>Streamlit Cloud"]
    N8N["n8n<br/>agendamento semanal"]

    IBGE -->|"src/ingestao/ibge.py<br/>localidades e lotes por ano e UF"| BRZ
    BCB -->|"src/ingestao/banco_central.py<br/>janelas de até 5 anos"| BRZ
    BRZ -->|"bronze_to_silver.py"| SLV
    SLV -->|"silver_to_gold.py"| GLD
    GLD -->|"leitura"| APP
    N8N -.->|"dispara a atualização"| BRZ
```

Cada camada só lê a camada imediatamente anterior. A Bronze nunca é apagada nem sobrescrita, então Silver e Gold podem ser reconstruídas a partir dela sem chamar as APIs de novo. O n8n dispara a atualização pelo GitHub Actions (seção 16).

---

# 3. Fontes de Dados

## IBGE

Fontes oficiais:

- [Estimativas da população dos municípios](https://www.ibge.gov.br/estatisticas/sociais/populacao/9103-estimativas-de-populacao): estimativa anual com referência em 1º de julho.
- [Produto Interno Bruto dos Municípios](https://www.ibge.gov.br/estatisticas/economicas/contas-nacionais/9088-produto-interno-bruto-dos-municipios.html): divulgação anual, com PIB municipal a preços correntes e PIB per capita.

Os indicadores municipais devem manter o ano de referência informado pela fonte. A disponibilidade e o ano mais recente de cada indicador podem diferir.

Indicadores utilizados:

### População Municipal

Campos:

- código município
- município
- ano
- população

### PIB Municipal

Campos:

- código município
- município
- ano
- PIB total

### PIB per Capita

Campos:

- código município
- município
- ano
- PIB per capita

---

## Banco Central

API do Sistema Gerenciador de Séries Temporais (SGS). O endpoint segue o formato `https://api.bcb.gov.br/dados/serie/bcdata.sgs.{codigo}/dados`, com parâmetros de formato e, quando aplicável, período de consulta.

Indicadores:

### Meta Selic

Código SGS: 432. Série diária, expressa em percentual ao ano. [Metadados oficiais](https://dadosabertos.bcb.gov.br/dataset/432-taxa-de-juros---meta-selic-definida-pelo-copom).

### IPCA

Fonte: SIDRA/IBGE, agregado 7060, variável 63 (variação mensal do IPCA), Brasil. A série está disponível a partir de janeiro de 2020.

### Dólar Comercial

Código SGS: 10813. Cotação diária de compra do dólar americano em moeda corrente por dólar. [Metadados oficiais](https://dadosabertos.bcb.gov.br/dataset/10813-taxa-de-cambio---livre---dolar-americano-compra).

O dólar pode ser exibido como contexto no dashboard, mas fica fora do score do ranking.

---

## Endpoints e parâmetros utilizados

| Indicador | Endpoint | Parâmetros e divisão das chamadas |
|---|---|---|
| Períodos disponíveis | `https://apisidra.ibge.gov.br/values/t/{tabela}/n1/1/v/{variavel}/p/all` | Consultado antes da coleta para saber quais anos existem em cada tabela. |
| População residente estimada | `https://apisidra.ibge.gov.br/values/t/6579/n6/in n3 {uf}/v/9324/p/{ano}` | Tabela 6579, variável 9324. Uma chamada por ano e por UF (27 UFs). |
| PIB municipal | `https://apisidra.ibge.gov.br/values/t/5938/n6/in n3 {uf}/v/37/p/{ano}` | Tabela 5938, variável 37, em mil reais. Uma chamada por ano e por UF. |
| PIB per capita | `https://servicodados.ibge.gov.br/api/v1/pesquisas/38/periodos/{ano}/indicadores/47001/resultados/N6[N3[{uf}]]` | Pesquisa 38, indicador 47001. Uma chamada por ano e por UF. |
| Localidades | `https://servicodados.ibge.gov.br/api/v1/localidades/{regioes,estados,estados/{uf}/municipios}` | Snapshots append-only de regiões e estados e uma chamada de municípios por UF a cada execução. |
| Selic e câmbio | `https://api.bcb.gov.br/dados/serie/bcdata.sgs.{serie}/dados` | SGS 432 e 10813; `formato=json`, `dataInicial` e `dataFinal` no formato `dd/MM/aaaa`. Janelas de até 5 anos (o limite da API é 10, mas a janela 2010-2018 da Selic passou a voltar 304 sem corpo). Carga inicial desde 01/01/2010. |
| IPCA | `https://apisidra.ibge.gov.br/values/t/7060/n1/1/v/63/p/{periodo}` | Uma chamada por período mensal disponível; tabela 7060, variável 63, Brasil. |

Todas as chamadas usam `requests` com timeout de 60 segundos e até 3 tentativas, com espera entre elas.

---

# 4. Estrutura de Armazenamento

O Supabase PostgreSQL persiste as tres camadas em schemas proprios: `bronze`, `silver` e `gold`. Bronze e Silver mantem os prefixos dos nomes das tabelas; Gold usa `gold.indicadores_municipio`, `gold.ranking_expansao` e `gold.contexto_macro`.

Parquet não é o formato de persistência principal. A exportação de dados em Parquet não está definida neste escopo.

---

# 5. Camada Bronze

Objetivo:

Armazenar exatamente o conteúdo retornado pelas APIs.

As chamadas serão feitas com a biblioteca Python `requests`. A coleta do IBGE deve dividir consultas grandes em lotes (por exemplo, por ano ou por estado), persistindo cada lote. Falhas simples de timeout e respostas HTTP com erro devem ser tratadas com `try/except` e registradas; uma falha em um lote não deve apagar nem sobrescrever respostas já coletadas.

Cada registro Bronze representa uma resposta original da API e deve preservar o JSON completo, sem transformação. Todas as tabelas Bronze devem incluir os campos abaixo:

| campo | tipo | descrição |
|---|---|---|
| payload_json | jsonb | Resposta JSON original completa. |
| fonte | text | Identificação da fonte: `IBGE` ou `BCB`. |
| endpoint | text | Endpoint chamado. |
| parametros | jsonb | Parâmetros enviados na chamada. |
| data_ingestao | timestamptz | Data e hora da ingestão. |

O destino é o Supabase PostgreSQL. A tabela `bronze_macroeconomia` aceita respostas BCB e IBGE. Cada resposta/lote deve ser preservado como veio da API, sem achatamento, conversão de tipos ou transformação nesta camada.

Fisicamente, Bronze, Silver e Gold usam schemas PostgreSQL próprios com os mesmos nomes (`bronze`, `silver`, `gold`). Cada tabela Bronze possui prefixo `bronze_`, cada tabela Silver possui prefixo `silver_` e Gold mantém os nomes definidos neste documento. Além dos campos abaixo, cada tabela Bronze tem `id` identity como chave primária.

Tabelas:

## bronze_localidades

Armazena snapshots JSON integrais da API de Localidades do IBGE para regiões, estados e municípios por UF. Cada execução acrescenta snapshots novos, sem substituir respostas anteriores.

---
## bronze_populacao

Armazena respostas da API do IBGE relativas à população, incluindo os campos comuns definidos acima.

---

## bronze_pib

Armazena respostas da API do IBGE relativas ao PIB municipal, incluindo os campos comuns definidos acima.

---

## bronze_macroeconomia

Armazena respostas BCB de Selic e câmbio e respostas IBGE de IPCA e localidades, incluindo os campos comuns definidos acima.

---

# 6. Camada Silver

Objetivo:

Transformar os JSONs brutos da Bronze em tabelas organizadas em modelo estrela, sem alterar os registros originais da Bronze.

## Modelo estrela

Dimensões:

- `silver_dim_regiao`
- `silver_dim_estado`
- `silver_dim_municipio`
- `silver_dim_calendario`

Fatos:

- `silver_fato_indicador_municipal`, para população e PIB;
- `silver_fato_indicador_macro`, para Selic, câmbio e IPCA.

As tabelas fato devem se relacionar às dimensões aplicáveis por chaves padronizadas. Códigos de município, estado e região devem seguir uma representação consistente entre fontes, permitindo a conexão dos dados. A granularidade de cada linha deve corresponder a uma combinação de localidade, período e valor; para indicadores nacionais, a localidade não se aplica.

## Regras de transformação Bronze → Silver

- Achatar o JSON aninhado do IBGE, gerando registros por localidade, período e valor.
- Converter datas/períodos para tipos de data e valores numéricos para tipos numéricos.
- Converter os marcadores de ausência `-` e `...` para nulo.
- Construir as dimensões de região, estado e município a partir dos snapshots da API de Localidades armazenados na Bronze.
- Remover registros duplicados na Silver.
- Transformar os fatos municipais de forma incremental: ler só os lotes Bronze de população e PIB gravados depois do lote mais recente já presente na Silver (`max(data_ingestao)` de `silver_fato_indicador_municipal`). Sem lote novo, nada é regravado. Para reler toda a Bronze, por exemplo depois de mudar uma regra de transformação, rodar com a variável de ambiente `SILVER_REPROCESSAR_TUDO=1`.

### Organização dos módulos de transformação

Cada tabela Silver e Gold deve ter seu próprio módulo Python em `src/transformacao/`, usando o nome da tabela como nome do arquivo (`silver_dim_municipio.py`, `silver_fato_indicador_macro.py`, `gold_indicadores_municipio.py`, por exemplo). Utilitários compartilhados devem ficar em módulo separado. `bronze_to_silver.py` e `silver_to_gold.py` atuam somente como orquestradores das transformações de suas camadas.

Como as fontes municipais fornecem alguns indicadores apenas por ano, a chave de calendário desses períodos usa 1º de janeiro como âncora técnica; o ano de referência permanece em coluna própria. Essa data não representa a data de publicação ou medição do PIB.

As tabelas abaixo são as que existem no banco, criadas pela migration `supabase/migrations/20261206000200_create_silver_star.sql`.

## silver_dim_regiao

| coluna | tipo | chave |
|---|---|---|
| codigo_regiao | text | PK |
| nome_regiao | text | |

## silver_dim_estado

| coluna | tipo | chave |
|---|---|---|
| codigo_estado | text | PK |
| sigla_uf | text | único |
| codigo_regiao | text | FK para `silver_dim_regiao` |

## silver_dim_municipio

| coluna | tipo | chave |
|---|---|---|
| codigo_municipio | text | PK (código IBGE de 7 dígitos) |
| municipio | text | |
| codigo_estado | text | FK para `silver_dim_estado` |

## silver_dim_calendario

| coluna | tipo | chave |
|---|---|---|
| data | date | PK |
| ano | integer | |
| mes | smallint | |
| dia | smallint | |

## silver_fato_indicador_municipal

Uma linha por município, ano e indicador (formato longo).

| coluna | tipo | chave |
|---|---|---|
| codigo_municipio | text | PK, FK para `silver_dim_municipio` |
| data | date | PK, FK para `silver_dim_calendario` (1º de janeiro do ano) |
| indicador | text | PK: `populacao`, `pib_total` ou `pib_per_capita` |
| ano_referencia | integer | ano informado pela fonte |
| valor | double precision | nulo quando a fonte traz `-` ou `...` |
| data_ingestao | timestamptz | herdada do registro Bronze |

## silver_fato_indicador_macro

Uma linha por data e indicador nacional.

| coluna | tipo | chave |
|---|---|---|
| data | date | PK, FK para `silver_dim_calendario` |
| indicador | text | PK: `selic`, `ipca` ou `cambio` |
| valor | double precision | |
| data_ingestao | timestamptz | herdada do registro Bronze |

Unidades de referência: `selic` em percentual ao ano, `ipca` em variação percentual mensal e `cambio` em moeda corrente por dólar americano. Para IPCA, o primeiro dia do mês é a chave técnica do período SIDRA; nas séries SGS, `data` preserva a data informada pela fonte.

As chaves primárias garantem que a mesma combinação de localidade, período e indicador não se repita; as cargas usam `on conflict` e podem ser executadas de novo sem gerar duplicados.

---

# 7. Transformações

## Bronze → Silver

Aplicar as regras de transformação e o modelo estrela definidos na seção 6.

---

## Silver → Gold

Processos:

- Calcular o crescimento populacional acumulado entre a população de cinco anos antes e a observação mais recente disponível, pela fórmula `((populacao_final / populacao_inicial) - 1) × 100`.
- Converter os indicadores municipais em percentis de 0 a 100 dentro do conjunto comparado. Valores maiores de população, crescimento e PIB per capita devem resultar em percentis maiores.
- Aplicar pesos definidos no PRD.
- Calcular score geral.
- Gerar ranking.

Municípios sem valor de PIB per capita permanecem em `gold.indicadores_municipio` com campos ausentes nulos e não recebem posição em `gold.ranking_expansao` até terem os três indicadores do ranking. Na carga atual, a cobertura completa de população é 2026; o crescimento compara 2021 a 2026; PIB total e per capita usam o último ano comum com cobertura completa.

O ano de referência deve acompanhar cada valor municipal. Como o PIB municipal é divulgado com defasagem em relação às estimativas populacionais, a proposta é usar o ano mais recente com cobertura para todos os municípios em cada indicador, sem exigir que população e PIB tenham o mesmo ano. Para o crescimento, comparar a população desse ano com a população de cinco anos antes. Mostrar os anos de referência no dashboard; assim, os dados mais novos de população não são descartados e a diferença de períodos fica visível para a Diretoria.

---

# 8. Camada Gold

Cada tabela Gold deve responder a uma necessidade definida no PRD e ter um propósito claro. As tabelas previstas são:

## `gold.indicadores_municipio`

Uma linha por município, reunindo os indicadores municipais para comparação e consulta.

| coluna | tipo |
|---|---|
| codigo_municipio | string |
| municipio | string |
| populacao_atual | bigint |
| ano_referencia_populacao | int |
| crescimento_populacional_pct | double |
| ano_inicio_crescimento | int |
| ano_fim_crescimento | int |
| pib_total | double |
| pib_per_capita | double |
| ano_referencia_pib | int |

## `gold.ranking_expansao`

Uma linha por município, ordenada pelo ranking de expansão. Deve apresentar a nota de cada critério, a nota final e a posição, usando exclusivamente os critérios e pesos definidos no PRD.

| coluna | tipo |
|---|---|
| codigo_municipio | string |
| municipio | string |
| score_populacao | double |
| score_crescimento | double |
| score_renda | double |
| score_final | double |
| ranking | int |

## `gold.contexto_macro`

Uma linha por período mensal, para apresentar a evolução de Selic, câmbio e IPCA como contexto econômico nacional. Esses indicadores não entram no score municipal, conforme o PRD.

| coluna | tipo |
|---|---|
| periodo | date |
| selic | double |
| cambio | double |
| ipca | double |

Por decisão do responsável, Selic e câmbio diários são consolidados pela média aritmética das observações disponíveis em cada mês. O IPCA permanece com sua observação mensal. `periodo` é armazenado como o primeiro dia do mês para identificar o mês consolidado.

---

# 9. Fórmula do Ranking

Score Final =

(0.3889 × Score População)

+

(0.2778 × Score Crescimento Populacional)

+

(0.3333 × Score PIB per Capita)

Para cada indicador, o percentil é calculado pela posição percentual linear: `((rank_médio - 1) / (n - 1)) × 100`, com valores empatados recebendo o mesmo percentil. Empates no score final compartilham posição no ranking (classificação competitiva; por exemplo, 1, 1, 3). Com um único município elegível, o percentil é 50.

Selic e IPCA são mantidos como contexto macroeconômico no dashboard. Como são indicadores nacionais, não geram `score_macroeconomia` por município nem entram na fórmula do ranking.

---

# 10. Tratamento de Limites da API do IBGE

Problema:

Grandes volumes de municípios e períodos podem causar falhas.

Estratégia:

- Consultar um indicador por vez.
- Dividir períodos quando necessário.
- Implementar retry automático.
- Persistir lotes imediatamente após cada coleta.
- Registrar falhas em logs.

---

# 11. Atualizações Incrementais

## IBGE

Periodicidade: anual.

Estratégia:

Buscar somente anos ainda não carregados.

Implementação: antes de coletar, `src/ingestao/ibge.py` lê os endpoints já gravados em `bronze_populacao` e `bronze_pib`. Cada endpoint identifica um lote (tabela, variável, ano e UF), então lotes já existentes são pulados e só anos novos, ou lotes que falharam antes, são chamados. Com a Bronze completa, a execução não grava nada e faz apenas as duas consultas de períodos disponíveis. Limitação conhecida: revisões que o IBGE faça em anos já coletados não são buscadas de novo.

---

## Banco Central

Periodicidade: diária.

Estratégia:

Buscar registros posteriores à última data disponível.

---

# 12. Dashboard

Página 1

Visão geral:

- Total de municípios
- Score médio
- Top 10 municípios

Página 2

Ranking:

- Filtro por UF
- Filtro de população
- Ranking completo

Página 3

Macroeconomia:

- Selic
- IPCA
- Dólar

---

# 13. Stack Tecnológica

## Linguagem

Python 3.11+

## Ambiente e Dependências

UV

Documentação:
https://docs.astral.sh/uv/

## Bibliotecas

- pandas
- numpy
- requests
- pyarrow
- streamlit
- plotly
- python-dotenv

## Armazenamento

Supabase PostgreSQL para persistência das camadas Bronze, Silver e Gold.

## Orquestração

n8n para agendamento e decisão; GitHub Actions para executar o pipeline Python. Ver seção 16.

## Versionamento

Git + GitHub

---

# 14. Gerenciamento de Ambiente

Arquivos utilizados:

- pyproject.toml
- uv.lock
- requirements.txt (gerado)

Todas as dependências devem ser gerenciadas por UV. O `requirements.txt` existe porque o enunciado exige e para quem preferir `pip`, mas não é editado à mão: ele é gerado a partir do `uv.lock` com `uv export --format requirements-txt --no-hashes --no-dev -o requirements.txt` e deve ser gerado de novo sempre que o `uv.lock` mudar.

---

# 15. Execução do Projeto

Instalar uv:

pip install uv

Criar ambiente virtual:

uv venv

Sincronizar dependências:

uv sync

Configurar o ambiente: copiar `.env.example` para `.env` e preencher as variáveis do Supabase. Aplicar as migrations de `supabase/migrations/` em ordem.

Executar ingestão:

uv run python -m src.ingestao.ibge

uv run python -m src.ingestao.banco_central

Executar transformações:

uv run python -m src.transformacao.bronze_to_silver

uv run python -m src.transformacao.silver_to_gold

Ou executar o pipeline completo (ingestão IBGE, ingestão BCB, Silver e Gold), parando na primeira etapa com falha:

uv run python -m src.pipeline

Executar dashboard:

uv run streamlit run src/app/app.py

---

# 16. Automação

Divisão de responsabilidades:

- **n8n** agenda a execução semanal, consulta no banco o último período salvo de cada fonte, compara com o que as APIs oferecem e decide se o pipeline precisa rodar.
- **GitHub Actions** (`.github/workflows/pipeline.yml`) executa `uv run python -m src.pipeline` num servidor do GitHub. O workflow não tem agendamento próprio: é disparado pelo n8n via `workflow_dispatch`, com um campo `motivo` que registra por que rodou. Também pode ser executado manualmente pela aba Actions.

As credenciais do Supabase ficam nos secrets do repositório (`SUPABASE_URL`, `SUPABASE_SECRET_KEY`, `SUPABASE_DB_URL`), nunca no código. O pipeline devolve código de saída 1 se qualquer etapa falhar, e o GitHub marca a execução como falha.

O workflow do n8n está exportado em `n8n/workflow_radar_expansao.json`. As credenciais (Postgres "Supabase Radar" e Header Auth "GitHub token") ficam só no n8n e precisam ser reconectadas ao importar.

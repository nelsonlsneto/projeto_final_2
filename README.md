# Radar de Expansão

Projeto de treino para apoiar a Diretoria de uma rede de escolas de idiomas na identificação de municípios que merecem análise complementar para expansão. O ranking usa dados públicos e não representa previsão de receita nem garante retorno.

## Situação atual

A etapa 6 concluiu as ingestões do IBGE e do Banco Central, as transformações Bronze → Silver e Silver → Gold no Supabase. O ambiente e as dependências são gerenciados por UV.

## Ambiente Supabase

O projeto usa o Supabase PostgreSQL como destino persistente das camadas Bronze, Silver e Gold. Para configurar o acesso local:

1. Copie `.env.example` para `.env`.
2. Preencha `SUPABASE_URL` com a URL do projeto e `SUPABASE_SECRET_KEY` com uma chave secreta de API do Supabase.
3. Mantenha `.env` apenas na máquina local; ele é ignorado pelo Git. Chaves secretas são somente para código executado no backend e não devem ser usadas no dashboard ou em código de cliente.

Para persistência direta pelo session pooler PostgreSQL, configure a connection string em `SUPABASE_DB_URL`, separada da chave REST `SUPABASE_SECRET_KEY`.

Instale e sincronize o ambiente com `uv sync`. O arquivo `uv.lock` fixa as versões resolvidas das dependências.

## Como o ranking será calculado

O score municipal será composto por percentis de 0 a 100 para:

- População: 38,89%
- Crescimento populacional acumulado nos últimos cinco anos: 27,78%
- PIB per capita: 33,33%

Selic e IPCA serão apresentados como contexto econômico nacional no dashboard e não entram no score. O dólar também pode aparecer como contexto, fora do ranking.

A classificação do resultado por faixas de prioridade está sugerida no PRD, mas ainda não foi aprovada como regra.

Municípios sem um ou mais indicadores permanecem na tabela Gold de indicadores com nulos e não recebem posição no ranking enquanto não tiverem cobertura completa. A normalização usa percentil linear; empates no score final compartilham a posição.

## Fontes de dados

- IBGE: [estimativas populacionais municipais](https://www.ibge.gov.br/estatisticas/sociais/populacao/9103-estimativas-de-populacao) e [PIB dos Municípios](https://www.ibge.gov.br/estatisticas/economicas/contas-nacionais/9088-produto-interno-bruto-dos-municipios.html).
- Banco Central: SGS — meta Selic (série 432), IPCA mensal (série 433) e dólar para venda (série 1, apenas como contexto).

O SPEC prevê usar o ano mais recente com cobertura para todos os municípios em cada indicador. Os anos de referência devem ser exibidos, pois população e PIB podem corresponder a períodos diferentes.

## Ingestão do Banco Central

A etapa 4 implementa a ingestão das séries SGS de meta Selic (432), IPCA (433) e dólar comercial (1) em `public.bronze_macroeconomia`. A carga inicial começa em 01/01/2010; as próximas execuções consultam apenas datas posteriores à última observação persistida por série. Cada resposta JSON completa e seus metadados são acrescentados sem sobrescrever o histórico. Execute com `uv run python -m src.ingestao.banco_central` após configurar `SUPABASE_DB_URL` no `.env` local.

## Arquitetura prevista

`APIs públicas → Bronze → Silver → Gold → Dashboard Streamlit`

As transformações Silver e Gold são organizadas em um arquivo Python por tabela, com módulos compartilhados para utilitários e um orquestrador por camada.

Execute a etapa Silver com `uv run python -m src.transformacao.bronze_to_silver`. Os indicadores anuais usam 1º de janeiro apenas como chave técnica do calendário; o ano informado pela fonte é mantido separadamente.

Na Gold, a população mais recente com cobertura completa corresponde a 2026, com crescimento comparado a 2021; os dados mais recentes disponíveis em comum para PIB total e PIB per capita correspondem a 2023. Selic e câmbio são consolidados pela média aritmética das observações disponíveis em cada mês; o IPCA mantém seu valor mensal. O mês corrente pode conter apenas observações parciais. Execute com `uv run python -m src.transformacao.silver_to_gold`.

Os dados das camadas Bronze, Silver e Gold serão persistidos em tabelas no Supabase PostgreSQL. O SPEC descreve as camadas, tabelas e componentes previstos.

## Ingestão do IBGE

A etapa 3 implementa a ingestão bruta das estimativas populacionais e do PIB municipal, incluindo PIB per capita, para as tabelas Bronze do Supabase. Configure `SUPABASE_URL` e `SUPABASE_SECRET_KEY` no `.env` local e execute com `uv run python -m src.ingestao.ibge`. Cada chamada por ano e UF é persistida com seu JSON original e metadados. A carga é incremental: lotes que já estão na Bronze são pulados, então novas execuções só chamam a API para anos novos ou lotes que falharam antes.

## Pipeline completo e automação

Para rodar tudo em ordem (ingestão do IBGE, ingestão do BCB, Silver e Gold), use `uv run python -m src.pipeline`. A execução para na primeira etapa que falhar e mostra o tempo de cada etapa.

A automação é dividida em duas partes: o n8n agenda e decide se há dados novos, e o GitHub Actions (`.github/workflows/pipeline.yml`) executa o pipeline. As credenciais ficam nos secrets do repositório. Detalhes na seção 16 do [SPEC](spec.md).

## Dashboard

App público: https://radar-expansao-pi2.streamlit.app

Páginas: **Visão geral** (indicadores, Top 10 e composição do score), **Ranking** (filtros por UF, população mínima e nome, com download em CSV) e **Contexto macro** (Selic, IPCA e dólar, apenas como contexto, sem entrar na nota).

O dashboard lê apenas as tabelas Gold, com um papel de banco somente leitura. A connection string fica no `.env` (local, variável `SUPABASE_DB_URL`) ou no painel Secrets do Streamlit Cloud. Para executar localmente: `uv run streamlit run src/app/app.py`.

## Como eu usei IA

Neste dashboard, a IA atuou como parceira de desenvolvimento: sugeriu a estrutura de páginas, revisou o código escrito pelo usuário e orientou a publicação. O registro completo está em `prompts/registro_do_projeto.md`.

## Documentação

- [PRD](prd.md): objetivo, escopo e regras de negócio.
- [SPEC](spec.md): fontes, arquitetura, dados e fórmula técnica.
- [AGENTS](agents.md): orientações para agentes de IA que atuarem no projeto.
- `prompts/`: registro dos principais prompts, entregas da IA e ajustes realizados.

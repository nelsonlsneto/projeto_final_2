# Radar de Expansão - Onde abrir a próxima escola de idiomas

> Um Lakehouse que puxa os dados oficiais do **IBGE** e do **Banco Central**, organiza em
> camadas Bronze, Silver e Gold no Supabase e entrega um ranking dos 5.570 municípios
> brasileiros para uma rede de escolas de idiomas decidir onde expandir.

Esse é o nosso **Projeto Integrador 2** da pós em Engenharia de Dados e IA. O cenário continua
na **Bússola Pública**, a consultoria fictícia do Projeto 1, agora com um produto novo: o
**Radar de Expansão**. E desta vez o projeto foi construído com IA como parceira de
desenvolvimento, com planejamento documentado e regras claras para ela.

**Dashboard publicado:** https://radar-expansao-pi2.streamlit.app

<!-- TODO: link do pitch quando estiver no repositório
> Apresentação (pitch de 6 slides): [`docs/apresentacao/...`](docs/apresentacao/)
-->

![Python](https://img.shields.io/badge/Python-3.12-blue)
![uv](https://img.shields.io/badge/Depend%C3%AAncias-uv-DE5FE9)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-Supabase-3ECF8E)
![Streamlit](https://img.shields.io/badge/Dashboard-Streamlit-FF4B4B)
![n8n](https://img.shields.io/badge/Automa%C3%A7%C3%A3o-n8n-EA4B71)
![GitHub Actions](https://img.shields.io/badge/Execu%C3%A7%C3%A3o-GitHub%20Actions-2088FF)

---

## O Problema

O nosso cliente é uma **rede nacional de escolas de idiomas**, que atende crianças,
universitários e profissionais. Hoje a expansão depende da percepção da equipe comercial e de
oportunidades que os franqueados trazem: "aquela cidade parece estar crescendo", "um conhecido
disse que lá tem movimento".

Isso gera decisões sem critério padronizado, difíceis de comparar entre cidades e muito
influenciadas por opinião. E os dados para fazer melhor já existem, são públicos e gratuitos:
o IBGE publica população e PIB de todos os municípios, e o Banco Central publica juros e câmbio.

O **Radar de Expansão** junta essas fontes e responde para a **Diretoria** da rede:

- Quais são os 10 melhores municípios para abrir uma escola nos próximos 12 meses?
- Quais estados concentram as melhores oportunidades?
- Quais cidades combinam renda alta e população crescendo?
- A Selic, o IPCA e o dólar favorecem expandir agora ou pedem mais cautela?

O ranking é uma **triagem** para apontar onde vale fazer uma análise mais a fundo. Ele não
prevê receita nem garante retorno. Todas as perguntas, critérios e o escopo estão no [PRD](prd.md).

---

## Como o ranking é calculado

Cada município recebe uma nota de 0 a 100 em três critérios, calculada por **percentil**
(a posição do município em relação aos outros):

| Critério | Peso | Por que entra |
|----------|------|---------------|
| **População** (2026) | 38,89% | Escola de idiomas precisa de uma base mínima de alunos em potencial |
| **Crescimento da população** em 5 anos (2021 a 2026) | 27,78% | Cidade crescendo tende a gerar mais demanda por educação |
| **PIB per capita** (2023) | 33,33% | Curso de idiomas é pago todo mês: renda maior, mais capacidade de pagar |

```
Score final = 0,3889 × nota população + 0,2778 × nota crescimento + 0,3333 × nota PIB per capita
```

- Os pesos vieram da proporção 35:25:30 definida no PRD, redistribuída para somar 100%.
- **Selic, IPCA e dólar não entram na nota.** Eles têm o mesmo valor para o país inteiro, então
  não mudam a ordem das cidades. Aparecem no dashboard como contexto para decidir o momento.
- População e PIB não são do mesmo ano porque o IBGE publica o PIB dos municípios com cerca de
  dois anos de atraso. A Gold guarda o ano de referência de cada indicador.
- Município sem algum dos três indicadores fica na tabela de indicadores, mas sem posição no
  ranking (hoje só Boa Esperança do Norte, MT, que ainda não tem PIB per capita na fonte).
- Empates no score final dividem a mesma posição.

---

## Arquitetura

Seguimos a **Arquitetura Medalhão** (Bronze → Silver → Gold), com as três camadas em schemas
separados do mesmo banco PostgreSQL no Supabase:

```mermaid
flowchart LR
    subgraph fontes["APIs públicas"]
        IBGE["IBGE<br/>Localidades e SIDRA 6579, 5938 e 7060<br/>Pesquisa 38 (PIB per capita)"]
        BCB["Banco Central<br/>SGS 432 e 10813"]
    end

    subgraph supabase["Supabase PostgreSQL"]
        BRZ["bronze schema<br/>JSON original em jsonb"]
        SLV["silver schema<br/>modelo estrela<br/>4 dimensões + 2 fatos"]
        GLD["gold schema<br/>indicadores_municipio,<br/>ranking_expansao, contexto_macro"]
    end

    N8N["n8n<br/>toda segunda às 6h"]
    GHA["GitHub Actions<br/>src.pipeline"]
    APP["Dashboard Streamlit<br/>Streamlit Cloud"]

    IBGE --> BRZ
    BCB --> BRZ
    BRZ --> SLV
    SLV --> GLD
    GLD --> APP
    N8N -->|"tem dado novo?<br/>dispara"| GHA
    GHA -->|"ingestão + Silver + Gold"| BRZ
```

| Camada | Onde | O que faz |
|--------|------|-----------|
| **Bronze** | schema `bronze` | Guarda a resposta da API exatamente como veio (`jsonb`), com fonte, endpoint, parâmetros e data da ingestão. Só recebe inserções, nunca apaga. |
| **Silver** | schema `silver` | Achata o JSON, converte tipos, troca `-` e `...` por nulo, padroniza códigos IBGE e remove duplicados. Modelo estrela. |
| **Gold** | schema `gold` | Tabelas prontas para responder às perguntas do PRD: indicadores, ranking e contexto macro. |
| **Dashboard** | Streamlit Cloud | Lê só a Gold, com um usuário de banco que só tem permissão de leitura. |
| **Automação** | n8n + GitHub Actions | O n8n verifica se há dado novo e dispara o pipeline Python no GitHub Actions. |

### Fontes e endpoints

| Dado | Fonte | Endpoint / série | Periodicidade |
|------|-------|------------------|---------------|
| Regiões, estados e municípios | IBGE Localidades | `/api/v1/localidades` | - |
| População residente estimada | IBGE SIDRA | tabela 6579, variável 9324 | anual |
| PIB dos municípios (mil R$) | IBGE SIDRA | tabela 5938, variável 37 | anual (cerca de 2 anos de atraso) |
| PIB per capita | IBGE Pesquisas | pesquisa 38, indicador 47001 | anual |
| IPCA mensal | IBGE SIDRA | tabela 7060, variável 63 | mensal (desde jan/2020) |
| Meta Selic | BCB SGS | série 432 | diária |
| Dólar (compra) | BCB SGS | série 10813 | diária |

Detalhes de parâmetros, lotes e regras de cada camada estão no [SPEC](spec.md).

---

## Modelo de Dados

**Bronze** (dado bruto, uma linha por chamada à API)
- `bronze_localidades` - snapshots de regiões, estados e municípios
- `bronze_populacao` - população por ano e UF
- `bronze_pib` - PIB total e PIB per capita por ano e UF
- `bronze_macroeconomia` - Selic, dólar (BCB) e IPCA (IBGE)

**Silver** (modelo estrela)
- Dimensões: `silver_dim_regiao` (5), `silver_dim_estado` (27), `silver_dim_municipio` (5.571) e `silver_dim_calendario`
- Fatos: `silver_fato_indicador_municipal` (população, PIB e PIB per capita em formato longo, 323 mil linhas) e `silver_fato_indicador_macro` (Selic, câmbio e IPCA, 10,5 mil linhas)

**Gold** (pronta para consumo)
- `gold.indicadores_municipio` - uma linha por município: população, crescimento, PIB, PIB per capita e o ano de referência de cada um (5.571 linhas)
- `gold.ranking_expansao` - nota de cada critério, score final e posição (5.570 linhas)
- `gold.contexto_macro` - Selic e dólar (média do mês) e IPCA por mês, de 2010 até hoje (204 meses)

Dá para rastrear um número da Gold até a Bronze: a Gold é montada a partir dos fatos da Silver,
cada fato da Silver herda a data de ingestão do registro Bronze de onde veio, e a Bronze guarda o
endpoint e os parâmetros exatos da chamada.

---

## Os cuidados com as APIs

A API do IBGE não aguenta pedidos grandes. Se você pede todos os municípios, de vários anos, numa
chamada só, ela devolve erro. Por isso a gente busca um ano e um estado por vez: são 594 chamadas
para a população e 1.188 para o PIB. Cada resposta é gravada assim que chega, e se uma chamada
falhar o script tenta de novo sem perder o que já foi salvo.

O Banco Central tem outro limite: cada consulta aceita no máximo 10 anos. Como a nossa série
começa em 2010, ela é buscada em pedaços de até 9 anos.

Quando o IBGE não tem um valor, ele manda `-` ou `...` no lugar do número. Na Silver esses
valores viram nulo.

Os anos também não batem. A população mais recente é de 2026, mas o PIB dos municípios só sai
com uns dois anos de atraso, então o último disponível é o de 2023. Cada indicador usa o ano mais
recente que tem dado para todas as cidades, e a Gold guarda qual ano foi usado.

Por fim, não faz sentido baixar tudo de novo toda semana. O pipeline olha o que já está na Bronze
e busca só o que falta: no IBGE, os anos e estados que ainda não foram baixados; no Banco Central,
as datas depois da última que está salva. Quando não tem nada novo, a execução termina rapidinho.

---

## Automação (n8n + GitHub Actions)

O workflow do n8n roda **toda segunda-feira às 6h** e faz o seguinte:

1. Consulta no Supabase o último período salvo de cada fonte (população, PIB, IPCA, Selic e dólar);
2. Pergunta às APIs do IBGE e do Banco Central qual é o período mais recente disponível;
3. Compara os dois. Se não houver nada novo, para por ali;
4. Se houver, dispara o pipeline no **GitHub Actions**, que roda `uv run python -m src.pipeline`
   (ingestão do IBGE, ingestão do BCB, Silver e Gold, nessa ordem);
5. Acompanha a execução até terminar e confere no banco se a Gold foi atualizada.

Fluxo: **Agendamento → Último período no banco → Períodos nas APIs → Tem dado novo? →
Dispara o GitHub Actions → Espera terminar → Confere o banco → Resumo**.

Escolhemos o n8n para agendar e decidir, e o GitHub Actions para executar o Python, porque assim
o código do pipeline é um só (o mesmo que roda na máquina de qualquer pessoa do grupo) e as
credenciais ficam nos secrets do repositório, nunca no workflow.

> Workflow exportado: [`n8n/workflow_radar_expansao.json`](n8n/workflow_radar_expansao.json)
> (importe no n8n e reconecte as credenciais de Postgres e do token do GitHub).

<!-- TODO: print da execução bem-sucedida do n8n
![Execução do workflow no n8n](docs/img/n8n_execucao.png)
-->

---

## Dashboard

**Link público:** https://radar-expansao-pi2.streamlit.app

Pensado para o diretor de expansão entender em 30 segundos quais cidades priorizar e por quê.

**Visão geral** - quantos municípios entraram no ranking, o Top 10 e quanto cada critério pesou
na nota de cada cidade. Tem uma seção explicando como o ranking é calculado.

![Visão geral do dashboard](docs/img/dashboard_visao_geral.jpg)

**Ranking** - a lista completa com filtros por estado, população mínima e nome, e download em CSV.
A posição mostrada é sempre a do ranking nacional.

<!-- TODO: print da página Ranking
![Página de ranking](docs/img/dashboard_ranking.jpg)
-->

**Contexto macro** - Selic, IPCA e dólar ao longo do tempo, para responder se o momento favorece
expandir. Esses indicadores não entram na nota.

<!-- TODO: print da página Contexto macro
![Página de contexto macro](docs/img/dashboard_macro.jpg)
-->

---

## Resultado: o que o ranking recomenda

| # | Município | UF | População | PIB per capita (R$) | Crescimento em 5 anos | Score |
|---|-----------|----|----------:|--------------------:|----------------------:|------:|
| 1 | Itajaí | SC | 302.247 | 182.523 | 33,4% | 98,3 |
| 2 | Maricá | RJ | 212.703 | 679.714 | 26,9% | 97,9 |
| 3 | Barueri | SP | 336.015 | 226.391 | 20,1% | 97,4 |
| 4 | Parauapebas | PA | 312.427 | 98.646 | 42,8% | 97,4 |
| 5 | Canaã dos Carajás | PA | 92.311 | 215.643 | 136,1% | 97,1 |
| 6 | Sorriso | MT | 128.727 | 124.271 | 35,6% | 96,7 |
| 7 | Cajamar | SP | 99.249 | 312.708 | 25,6% | 96,4 |
| 8 | Luís Eduardo Magalhães | BA | 119.947 | 107.118 | 29,4% | 95,9 |
| 9 | Primavera do Leste | MT | 99.053 | 100.665 | 55,1% | 95,9 |
| 10 | Nova Lima | MG | 122.683 | 111.440 | 26,0% | 95,8 |

**Como ler:** o Top 10 é formado por **cidades médias, entre 90 e 340 mil habitantes, que
crescem rápido e têm PIB per capita alto**. Nenhuma capital aparece: elas ganham em população,
mas perdem em crescimento e PIB per capita. O ranking aponta para cidades do agronegócio
(Sorriso, Primavera do Leste, Luís Eduardo Magalhães), polos logísticos e industriais (Itajaí,
Barueri, Cajamar) e cidades ligadas à mineração e ao petróleo.

### Limitações

- **PIB per capita alto nem sempre é renda das famílias.** Em cidades com mineração, royalties
  de petróleo ou grandes centros logísticos (Maricá, Parauapebas, Canaã dos Carajás, Cajamar), o
  PIB é alto por causa das empresas, não necessariamente do salário de quem mora lá. Essas
  cidades merecem uma checagem extra antes de qualquer decisão.
- O ranking não considera concorrência, preço de imóvel nem dados internos da rede (fora do
  escopo do PRD). Ele aponta onde olhar primeiro, não onde abrir.
- Revisões que o IBGE faça em anos já coletados não são buscadas de novo.

---

## Decisões Técnicas

- **Tudo no Supabase, em três schemas.** Bronze, Silver e Gold ficam no mesmo banco PostgreSQL,
  separados por schema. Sem arquivos locais: o grupo inteiro e o dashboard enxergam os mesmos dados.
- **Bronze só recebe inserções.** Nunca apagamos nem atualizamos dado bruto. Quando trocamos a
  fonte do IPCA e do câmbio, os lotes antigos continuaram lá e a Silver passou a ignorá-los.
- **Normalização por percentil.** Cada nota é a posição relativa da cidade, então um valor muito
  fora da curva (como o PIB per capita de Maricá) não achata a nota de todas as outras.
- **Um arquivo Python por tabela** nas camadas Silver e Gold, com um orquestrador por camada.
  Fica fácil achar onde cada tabela é montada.
- **Um único comando para o pipeline** (`src/pipeline.py`), que para na primeira etapa que falhar.
  É o mesmo comando que o GitHub Actions roda.
- **n8n decide, GitHub Actions executa.** O n8n compara períodos e dispara; o Python roda num
  servidor do GitHub com as credenciais guardadas como secrets.
- **Dashboard com usuário somente leitura.** O app usa um papel de banco que só faz `SELECT`
  nas tabelas Gold.
- **`uv` para dependências** (`pyproject.toml` + `uv.lock`), garantindo o mesmo ambiente em
  qualquer máquina.
- **Segredos fora do Git.** Credenciais ficam no `.env` (ignorado pelo `.gitignore`), nos secrets
  do GitHub e nos secrets do Streamlit Cloud. O repositório só tem o `.env.example`.

---

## Como Rodar

### Pré-requisitos
- Python 3.12
- [uv](https://docs.astral.sh/uv/)
- Um projeto no [Supabase](https://supabase.com) (plano gratuito)

### Passos

```powershell
# 1. Clonar o repositório
git clone https://github.com/nelsonlsneto/projeto_final_2.git
cd projeto_final_2

# 2. Instalar as dependências
uv sync

# 3. Configurar a conexão com o banco
copy .env.example .env
#    Preencha SUPABASE_DB_URL com a connection string do session pooler do Supabase.
#    SUPABASE_URL e SUPABASE_SECRET_KEY só são usadas pelo teste em src/utils/testar_chave_supabase.py.

# 4. Criar os schemas e as tabelas
#    Aplique, em ordem, os arquivos de supabase/migrations/
#    (pelo SQL Editor do Supabase ou com a CLI: supabase db push)

# 5. Rodar o pipeline completo (IBGE, Banco Central, Silver e Gold)
uv run python -m src.pipeline

# 6. Abrir o dashboard
uv run streamlit run src/app/app.py
```

Cada etapa também pode rodar sozinha:

```powershell
uv run python -m src.ingestao.ibge
uv run python -m src.ingestao.banco_central
uv run python -m src.transformacao.bronze_to_silver
uv run python -m src.transformacao.silver_to_gold
```

A primeira carga leva alguns minutos (cerca de 1.800 chamadas ao IBGE). As seguintes só buscam
o que é novo.

> **Nunca** commite o arquivo `.env`. Ele já está no `.gitignore`.

---

## Estrutura do Repositório

```
projeto_final_2/
├── README.md
├── prd.md                  # O que o cliente quer: problema, perguntas, critérios e escopo
├── spec.md                 # Como construir: fontes, arquitetura, tabelas e regras
├── agents.md               # Regras da casa para a IA
├── plan.md                 # Plano de etapas do projeto
├── prompts/                # Registro dos prompts, do que a IA entregou e dos ajustes
├── src/
│   ├── ingestao/           # IBGE e Banco Central -> Bronze
│   ├── transformacao/      # Bronze -> Silver -> Gold (um arquivo por tabela)
│   ├── app/                # Dashboard Streamlit
│   ├── utils/              # Testes de conexão com o Supabase
│   └── pipeline.py         # Roda tudo em ordem
├── supabase/migrations/    # Criação dos schemas, tabelas e permissões
├── n8n/                    # Workflow exportado
├── .github/workflows/      # Pipeline no GitHub Actions
├── docs/img/               # Prints
├── pyproject.toml          # Dependências (uv)
├── uv.lock
└── .env.example
```

---

## Como usamos IA neste projeto

A IA foi parceira de desenvolvimento do começo ao fim, mas sempre numa ordem: primeiro os
documentos, depois o código.

1. **Planejamento antes do código.** O PRD, o SPEC e o AGENTS foram escritos com a IA e revisados
   pelo grupo. A instrução era "não invente nada; se não souber, pergunte". Foi assim que
   decidimos, por exemplo, tirar a Selic e o IPCA da nota e usar percentil na normalização.
2. **Regras da casa.** O [`agents.md`](agents.md) diz o que a IA sempre faz (ler PRD e SPEC antes
   de qualquer tarefa, registrar o prompt de cada etapa) e o que nunca faz (apagar dado da Bronze,
   colocar chave no código, mudar o modelo sem atualizar o SPEC, inventar regra de negócio).
3. **Uma etapa de cada vez.** Ingestão, Silver, Gold, dashboard e automação foram feitos em
   etapas separadas, cada uma autorizada antes de começar e com as contagens conferidas no banco
   ao final.
4. **A IA propõe, o grupo decide.** Exemplos de decisões nossas: começar a carga do Banco Central
   em 2010, deixar fora do ranking os municípios sem PIB em vez de inventar um valor, trocar o KPI
   de "score médio" por "score do 10º colocado" no dashboard e trocar as fontes do IPCA e do
   câmbio para as que o enunciado pede.
5. **Revisão de segurança.** No workflow do GitHub Actions, uma revisão apontou ações sem versão
   fixa e secrets visíveis em todos os passos. Corrigimos antes de usar.

Cada etapa está registrada em [`prompts/registro_do_projeto.md`](prompts/registro_do_projeto.md),
com o prompt, o que a IA entregou e o que precisamos ajustar.

---

## Documentação

- [PRD](prd.md): objetivo, cliente, perguntas de negócio, critérios e escopo.
- [SPEC](spec.md): fontes, arquitetura, modelo das tabelas, regras de transformação e automação.
- [AGENTS](agents.md): regras para agentes de IA que atuam no projeto.
- [`prompts/`](prompts/): registro do processo com IA.

---

## Autores e Contribuidores
- Gabriel Ferreira Davila - [@Ferreira0826](https://github.com/Ferreira0826)
- Natasha Sugiyama - [@nasugiyama](https://github.com/nasugiyama)
- Nelson L. S. Neto - [@nelsonlsneto](https://github.com/nelsonlsneto)
- Raphael Gonçalves de Melo Valente - [@rgmelovalente](https://github.com/rgmelovalente)

---

_Projeto desenvolvido como Projeto Integrador 2 da pós-graduação em Engenharia de Dados e IA._

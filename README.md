# Radar de Expansão - Onde abrir a próxima escola de idiomas

> Um Lakehouse que puxa os dados oficiais do **IBGE** e do **Banco Central**, organiza em
> camadas Bronze, Silver e Gold no Supabase e entrega um ranking dos 5.570 municípios
> brasileiros para uma rede de escolas de idiomas decidir onde expandir.

Esse é o nosso **Projeto Integrador 2** da pós em Engenharia de Dados e IA. O cenário continua
na **Bússola Pública**, a consultoria fictícia do Projeto 1, agora com um produto novo: o
**Radar de Expansão**. E desta vez o projeto foi construído com IA como parceira de
desenvolvimento, com planejamento documentado e regras claras para ela.

**Dashboard publicado:** https://radar-expansao-main.streamlit.app

> Apresentação (pitch de 6 slides): [`docs/apresentacao/Radar_Expansao_Pitch.pptx`](docs/apresentacao/Radar_Expansao_Pitch.pptx)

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
começa em 2010, ela é buscada em pedaços de 5 anos. (Usávamos 9, mas ao testar o projeto do
zero, num banco vazio, a consulta de 2010 a 2018 da Selic passou a voltar vazia; com 5 anos funciona.)

Quando o IBGE não tem um valor, ele manda `-` ou `...` no lugar do número. Na Silver esses
valores viram nulo.

Os anos também não batem. A população mais recente é de 2026, mas o PIB dos municípios só sai
com uns dois anos de atraso, então o último disponível é o de 2023. Cada indicador usa o ano mais
recente que tem dado para todas as cidades, e a Gold guarda qual ano foi usado.

Por fim, não faz sentido baixar tudo de novo toda semana. O pipeline olha o que já está na Bronze
e busca só o que falta: no IBGE, os anos e estados que ainda não foram baixados; no Banco Central,
as datas depois da última que está salva. Quando não tem nada novo, a execução termina rapidinho.
A Silver segue a mesma ideia: só transforma os lotes de população e PIB que chegaram depois da
última carga. E quando o Banco Central ainda não publicou a cotação do dia (fim de semana, feriado
ou antes do horário), ele responde "não encontrado"; o pipeline entende isso como "sem dado novo",
não como erro.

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

Primeira execução completa, em 15/12/2026: o n8n viu dado novo, disparou o GitHub Actions,
acompanhou a execução minuto a minuto e conferiu a Gold no final.

![Execução do workflow no n8n](docs/img/n8n_execucao.png)

Essa primeira execução levou 19 minutos, porque a Silver regravava todas as 323 mil linhas de
municípios a cada rodada. Depois de deixar a Silver incremental, o pipeline completo no Actions caiu
para **3,7 minutos**, abaixo dos 15 minutos que o PRD pede.

Quando não há nada novo, o fluxo para em "Sem dados novos" e nem chega a disparar o Actions:

![Execução sem dados novos](docs/img/n8n_sem_dados_novos.png)

---

## Dashboard

**Link público:** https://radar-expansao-main.streamlit.app

Pensado para o diretor de expansão entender em 30 segundos quais cidades priorizar e por quê.

**Visão geral** - quantos municípios entraram no ranking, o Top 10 e quanto cada critério pesou
na nota de cada cidade. Tem uma seção explicando como o ranking é calculado.

![Visão geral do dashboard](docs/img/dashboard_visao_geral.jpg)

**Ranking** - a lista completa, com população, PIB, PIB per capita e as notas de cada município,
filtros por região, estado, população mínima e nome, e download em CSV.
A posição mostrada é sempre a do ranking nacional.

![Página de ranking](docs/img/dashboard_ranking.jpg)

**Contexto macro** - Selic, IPCA e dólar ao longo do tempo, para responder se o momento favorece
expandir. Esses indicadores não entram na nota.

![Página de contexto macro](docs/img/dashboard_macro.jpg)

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

Deixamos as três camadas no mesmo banco do Supabase, cada uma no seu schema (`bronze`, `silver`
e `gold`). No Projeto 1, a Silver e a Gold eram arquivos Parquet e só o resultado final
ia para o banco. Aqui as três camadas ficam no banco, e todo mundo do grupo, além do próprio
dashboard, olha para os mesmos dados.

A Bronze nunca é apagada nem alterada, só recebe linhas novas. Isso salvou a gente quando
descobrimos que o IPCA e o câmbio estavam vindo de séries diferentes das que o enunciado pede:
trocamos a fonte, os lotes antigos continuaram guardados e a Silver simplesmente passou a
ignorá-los.

Para dar nota aos municípios usamos percentil, ou seja, a posição da cidade em relação às
outras. Se usássemos a escala do menor ao maior valor, uma cidade muito fora da curva, como
Maricá com PIB per capita de quase R$ 680 mil, deixaria quase todas as outras com nota perto de
zero.

No código, cada tabela da Silver e da Gold tem o seu próprio arquivo Python, com um arquivo que
chama todos na ordem certa. E o pipeline inteiro roda com um comando só (`src/pipeline.py`), que
para na primeira etapa que der erro. É esse mesmo comando que roda no GitHub Actions, então o que
funciona na máquina de alguém do grupo funciona na automação.

Na automação, o n8n só decide se precisa rodar; quem executa o Python é o GitHub Actions. Assim
as credenciais do banco ficam guardadas nos secrets do GitHub, e não dentro do workflow.

O dashboard acessa o banco com um usuário que só consegue ler as tabelas da Gold. Mesmo que
alguém descubra a senha dele, não dá para apagar nem mudar nada.

As dependências são gerenciadas com o `uv` (`pyproject.toml` e `uv.lock`), que trava as versões
e garante o mesmo ambiente em qualquer computador. E nenhuma senha vai para o Git: elas ficam no
`.env` de cada um (que está no `.gitignore`), nos secrets do GitHub e nos do Streamlit Cloud. No
repositório só tem o `.env.example`, com os nomes das variáveis em branco.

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
# ou, com pip tradicional:
pip install -r requirements.txt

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
o que é novo, e a Silver só transforma os lotes de população e PIB que chegaram depois da última
carga. Se precisar reconstruir a Silver inteira (por exemplo, depois de mudar uma regra de
transformação), rode com `$env:SILVER_REPROCESSAR_TUDO = "1"` antes do comando.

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
├── docs/apresentacao/      # Pitch de 6 slides
├── docs/img/               # Prints
├── pyproject.toml          # Dependências (uv)
├── uv.lock
├── requirements.txt        # Dependências (pip), gerado a partir do uv.lock
└── .env.example
```

---

## Como usamos IA neste projeto

Usamos IA em praticamente todas as etapas, mas começamos pelos documentos e não pelo código.
Antes de qualquer script, escrevemos o PRD, o SPEC e o AGENTS junto com a IA. A instrução que
mais repetimos foi "não invente nada; se não souber, pergunte". Isso fez a IA parar e perguntar
em vários pontos que a gente ainda não tinha pensado, e foi nessas conversas que decidimos, por
exemplo, que Selic e IPCA não entram na nota e que a nota seria por percentil.

O [`agents.md`](agents.md) virou o manual da IA dentro do repositório. Ele manda ler o PRD e o
SPEC antes de qualquer tarefa e registrar o prompt de cada etapa, e proíbe apagar dado da Bronze,
colocar senha no código, mudar o modelo sem atualizar o SPEC e criar regra de negócio por conta
própria.

Fomos uma etapa de cada vez: ingestão, Silver, Gold, dashboard e automação. Ao final de cada uma,
conferíamos as contagens no banco antes de liberar a próxima. No dashboard, o Gabriel pediu que a
IA fosse orientando em vez de fazer tudo sozinha, e ele mesmo escreveu as páginas.

A IA sugeria e a gente decidia. Algumas decisões foram nossas e mudaram o que ela tinha proposto:
a carga do Banco Central começa em 2010, município sem PIB fica fora do ranking em vez de receber
um valor inventado, o dashboard mostra o score do 10º colocado no lugar do score médio, e o IPCA e
o câmbio passaram a vir das séries que o enunciado pede.

Também usamos a IA para revisar. Numa dessas revisões, ela apontou que o workflow do GitHub
Actions usava ações sem versão fixa e deixava as senhas visíveis para todos os passos.
Corrigimos isso antes da primeira execução.

Tudo isso está registrado em [`prompts/registro_do_projeto.md`](prompts/registro_do_projeto.md):
para cada etapa, o que pedimos, o que a IA entregou e o que precisamos ajustar.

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

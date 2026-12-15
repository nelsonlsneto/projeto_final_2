# Registro do Processo com IA

Este arquivo resume os principais prompts, entregas e ajustes feitos durante a revisão da documentação do projeto. Pedidos rotineiros e mensagens intermediárias não foram transcritos integralmente.

## Etapa: PRD

### Prompt

“Vamos aplicar as melhorias sugeridas em cada documento, começando pelo PRD. Faça as alterações necessárias. Não invente nada. Se não souber responder, me pergunte primeiro. Assim que terminarmos esse arquivo .md, vamos fazer os outros.”

### Entrega da IA

O PRD foi atualizado para identificar a Diretoria como usuária principal; definir os próximos 12 meses como horizonte de planejamento e os últimos cinco anos como período de análise do crescimento; esclarecer que o ranking é uma triagem e não uma previsão de receita; e registrar uma proposta de classificação por quintis, explicitamente pendente de aprovação. Os critérios de sucesso existentes foram mantidos.

### Ajustes realizados

O usuário confirmou a Diretoria, os períodos de 12 meses e cinco anos, e a manutenção dos critérios de sucesso. Depois, decidiu que Selic e IPCA devem servir como contexto econômico, sem entrar no score municipal. A IA atualizou o PRD para redistribuir proporcionalmente os pesos originais entre os três indicadores municipais: população 38,89%, crescimento 27,78% e PIB per capita 33,33%.

## Etapa: SPEC

### Prompt

“Vamos ao próximo arquivo.” O trabalho deveria seguir o PRD atualizado e não presumir decisões ausentes.

### Entrega da IA

O SPEC foi atualizado com referências oficiais das fontes, definições das séries macroeconômicas, unidades, cálculo acumulado do crescimento em cinco anos, normalização por percentis e anos de referência nos dados Gold. A fórmula e o esquema Gold foram alinhados ao PRD, sem score macroeconômico municipal.

### Ajustes realizados

O usuário escolheu percentis para a normalização e a variação acumulada para o crescimento. O dólar ficou fora do ranking, podendo aparecer apenas como contexto. Para a defasagem do PIB, ficou registrada como proposta a utilização do ano mais recente com cobertura municipal em cada indicador, exibindo os anos de referência no dashboard.

## Etapa: AGENTS

### Prompt

“Próximo arquivo.”

### Entrega da IA

O AGENTS foi atualizado para instruir a IA a perguntar quando faltar uma decisão de produto ou metodologia, marcar recomendações como propostas até aprovação, preservar o histórico bruto da camada Bronze e registrar prompts relevantes sem incluir segredos.

### Ajustes realizados

Nenhum ajuste adicional solicitado nesta etapa.

## Etapa: README

### Prompt

“Criei a pasta, você pode criar o arquivo e preencher o que já foi feito? Mas primeiro, vamos seguir com o arquivo README.”

### Entrega da IA

O README foi alinhado ao PRD e ao SPEC. Informa que o projeto está na fase de documentação, resume a fórmula aprovada, identifica as fontes e evita oferecer comandos de execução para código e dependências que ainda não existem.

### Ajustes realizados

Nenhum ajuste adicional solicitado nesta etapa até o momento.

## Etapa: Preparação do Projeto (Etapa 2)

### Prompt

O usuário pediu para conectar o projeto ao Supabase usando o MCP e forneceu os comandos de configuração e autenticação. Em seguida, pediu que a configuração do ambiente Supabase fosse incluída na etapa 2 e que todo esse preparo fosse feito. Também orientou que este registro seja atualizado e que essa obrigação seja documentada se ainda não estivesse prevista.

### Entrega da IA

O servidor MCP do Supabase foi configurado e autenticado. O acesso ao projeto foi confirmado pelo MCP, e não foram encontradas tabelas nos schemas `public` e `gold`. O ambiente foi preparado com `pyproject.toml`, `uv.lock`, dependências da SPEC sincronizadas por UV, `.env.example` e `.gitignore`; o `.env` local recebeu a URL do projeto e mantém vazia a variável da chave secreta para preenchimento local. O README e o plano foram atualizados, e a etapa 2 foi marcada como concluída.

### Ajustes realizados

O escopo da etapa 2 foi ampliado para incluir explicitamente a configuração do ambiente Supabase. A regra de `agents.md` foi detalhada para exigir a atualização deste registro ao concluir cada etapa, incluindo objetivo/resumo do prompt, resposta e ajustes, sem registrar segredos.

## Etapa 3 — Ingestão de dados do IBGE

### Objetivo

Implementar a ingestão dos dados municipais de população e PIB do IBGE, conforme PRD, SPEC e plan.md.

### Prompt ou resumo fiel do prompt

“Começar etapa 3.” A execução deveria ficar restrita à ingestão do IBGE, persistir respostas brutas e metadados nas tabelas Bronze, atualizar os registros da etapa e aguardar autorização antes da etapa seguinte.

### Resposta da IA

Foi criado `src/ingestao/ibge.py` com chamadas `requests` às APIs do SIDRA e de pesquisas do IBGE. População e PIB são consultados por ano e UF, com retry para timeout/erro HTTP, logs, persistência imediata por lote e inserções sem upsert. As respostas completas e os metadados são armazenados nas tabelas Bronze. Uma migration local foi criada e as tabelas `public.bronze_populacao` e `public.bronze_pib` foram aplicadas no Supabase.

### Ajustes realizados

A consulta de PIB per capita usa a API de pesquisas do IBGE (pesquisa 38, indicador 47001), além da tabela SIDRA 5938 para PIB total. Após testes anteriores de autenticação e rede, o session pooler conectou com sucesso. O coletor persistiu 594 lotes de população (2001–2026) e 1.188 lotes de PIB total e per capita (2002–2023) usando `SUPABASE_DB_URL` e `psycopg`; as contagens foram confirmadas no Supabase. O coletor preserva o payload JSON original e acrescenta cada resposta sem sobrescrever registros.

## Etapa 4 — Ingestão de dados do Banco Central

### Objetivo

Implementar a coleta das séries SGS previstas na SPEC e persistir respostas JSON completas na tabela Bronze do Supabase, sem alterar o histórico existente.

### Prompt ou resumo fiel do prompt

O usuário pediu para retomar o projeto, ler `agents.md`, `prd.md`, `spec.md` e `plan.md`, e começar a etapa 4. Durante a implementação, definiu que a data inicial da carga deve ser 2010.

### Resposta da IA

Foi criado `src/ingestao/banco_central.py` para consultar as séries SGS 432 (Selic), 433 (IPCA) e 1 (câmbio), com `requests`, timeout, retry, logs e persistência incremental por janelas menores que dez anos. Cada janela preserva o JSON recebido e os metadados em uma inserção append-only. Foi criada e aplicada a migration da tabela `public.bronze_macroeconomia`.

### Ajustes realizados

A carga inicial foi definida pelo usuário para começar em 01/01/2010. A execução inicial persistiu duas janelas por série, totalizando 6.184 observações de Selic, 202 de IPCA e 4.250 de câmbio. As contagens foram verificadas no Supabase. A rotina seguinte continua após a última data observada de cada série; consolidação mensal não foi definida nem implementada nesta etapa.

## Etapa 5 — Transformação Bronze para Silver

### Objetivo

Transformar os dados brutos do IBGE e Banco Central nas dimensões e fatos Silver do modelo estrela, preservando Bronze e atendendo às regras de tipo, nulidade, códigos e deduplicação da SPEC.

### Prompt ou resumo fiel do prompt

O usuário pediu para ler `agents.md`, `prd.md`, `spec.md` e `plan.md` e começar a etapa 5. Em seguida, determinou que cada tabela tivesse um arquivo Python próprio e estendeu essa organização à transformação Silver → Gold, pedindo atualização dos arquivos Markdown.

### Resposta da IA

Foram criadas migrations e módulos individuais para cada uma das seis tabelas Silver. O orquestrador atualiza dimensões geográficas e de calendário antes dos fatos municipais e macro. Os dados do SIDRA, da API de pesquisas do IBGE e do SGS são achatados, tipados e deduplicados por suas chaves de granularidade. Foi documentado que 1º de janeiro é uma chave técnica para períodos anuais, mantendo o ano de referência em coluna própria. A convenção de arquivo por tabela foi documentada também para Gold, sem iniciar a etapa 6.

### Ajustes realizados

A tabela `silver_dim_municipio` contém 5.571 códigos municipais observados na população. O fato de PIB per capita tem 77.980 observações (2010–2023); o município Boa Esperança do Norte (MT), presente na dimensão, não tem PIB per capita nesse período da fonte. A execução carregou 323.082 fatos municipais e 10.636 observações macro, sem payloads com falha. As contagens foram conferidas no Supabase. A regra de cobertura para ranking Gold permanece para a etapa 6 e não foi presumida aqui.

## Etapa 6 — Transformação Silver para Gold

### Objetivo

Gerar as três tabelas Gold aprovadas, respeitando os indicadores, fórmulas e pesos do PRD e a organização de um arquivo Python por tabela.

### Prompt ou resumo fiel do prompt

O usuário autorizou iniciar a etapa 6. Ao ser consultado, decidiu manter municípios sem PIB per capita na tabela de indicadores sem score, consolidar Selic e câmbio pela média mensal, calcular percentis pela posição percentual linear `((rank médio - 1) / (n - 1)) × 100` e compartilhar posições quando houver empate no score final.

### Resposta da IA

Foram criados `gold.indicadores_municipio`, `gold.ranking_expansao` e `gold.contexto_macro`, cada qual com seu módulo Python, além do orquestrador `silver_to_gold.py`. A população atual usa o último ano completo (2026), o crescimento compara 2021–2026 e PIB total e PIB per capita usam o último ano comum com cobertura completa (2023). O ranking aplica os pesos do PRD e apenas inclui municípios com os três critérios disponíveis. Selic e câmbio são consolidados pela média das observações disponíveis em cada mês; IPCA permanece mensal.

### Ajustes realizados

Boa Esperança do Norte (MT) permanece em `gold.indicadores_municipio` com PIB per capita e crescimento nulos, sem posição no ranking. As tabelas foram criadas e carregadas: 5.571 linhas de indicadores, 5.570 posições no ranking e 204 períodos macro (2010-01 a 2026-12). Verificados os limites 0–100 dos percentis e a ausência de empates na carga atual. Não foram criadas faixas de prioridade, cuja adoção continua pendente de aprovação.

## Etapa: Dashboard Streamlit

### Prompt

“Preciso que vc vá me orientando e não faça tudo sozinho.” Depois: “Monte um layout bem estruturado e com um visual bem explicativo no streamlit.”

### Entrega da IA

A IA orientou a construção passo a passo: criou um papel de banco somente leitura para o dashboard, propôs um mockup de três páginas, revisou o código escrito pelo usuário (acesso ao banco com cache, páginas Visão geral, Ranking e Contexto macro) e guiou a publicação no Streamlit Community Cloud. Nenhuma credencial foi compartilhada no chat.

### Ajustes realizados

O usuário aprovou o mockup de três páginas, trocou o KPI de score médio pelo score do 10º colocado, adotou um tema azul inspirado em uma referência visual, corrigiu textos e formatação em português, e escolheu publicar a partir de um fork porque o Streamlit exige permissão de administrador no repositório original.

## Revisão da documentação técnica (spec.md)

### Objetivo

Alinhar o `spec.md` ao que foi realmente implementado nas etapas 3 a 6 e cobrir itens do enunciado que faltavam: diagrama de arquitetura e endpoints com parâmetros.

### Prompt ou resumo fiel do prompt

A Natasha pediu uma revisão do projeto comparando o repositório com o enunciado do Projeto Integrador 2. Depois de ver os pontos levantados, pediu para adiantar os ajustes que não dependiam do restante do grupo nem de acesso ao banco, sem alterar código, pesos ou modelo de dados.

### Resposta da IA

A IA comparou o `spec.md` com as migrations e os módulos de `src/` e encontrou três divergências: a seção Silver ainda descrevia tabelas antigas (`silver_populacao`, `silver_pib`, `silver_indicadores_macro`) que não existem no banco, os comandos de execução apontavam para `src/ingestao/main.py`, que não existe, e a arquitetura estava só em texto. Propôs substituir a seção Silver pelas seis tabelas do modelo estrela, com chaves e relacionamentos, adicionar uma tabela de endpoints e parâmetros, um diagrama Mermaid e os comandos corretos com `python -m`.

### Ajustes realizados

A revisão final fica com o grupo, na pull request. Foi registrado que Bronze e Silver ficam no schema `public` com prefixo e que a ingestão do IBGE ainda recoleta todos os anos a cada execução; os dois pontos ficaram documentados como estão, sem mudança de código, para serem discutidos com o grupo. As fontes de IPCA e dólar não foram alteradas no spec, porque a troca para o IBGE (agregado 7060) e para a série SGS 10813 ainda depende de decisão do grupo.

## Etapa 8 (parte 1): Pipeline único, ingestão incremental do IBGE e GitHub Actions

### Objetivo

Preparar o pipeline para ser executado sozinho pelo n8n, atendendo ao enunciado: verificar o que já foi salvo, buscar só o que é novo e atualizar as três camadas.

### Prompt ou resumo fiel do prompt

A Natasha decidiu, com o grupo, que o n8n agenda e decide se há dados novos e o GitHub Actions executa o Python, para não depender do computador de ninguém. Pediu para fazer o comando único do pipeline, o workflow do Actions e a ingestão incremental do IBGE antes de o Nelson mexer no `ibge.py` para as correções de IPCA, dólar e schemas.

### Resposta da IA

A IA propôs identificar cada lote do IBGE pelo endpoint gravado na Bronze, que já contém tabela, variável, ano e UF: lotes existentes são pulados e lotes que falharam antes são coletados de novo. Criou `src/pipeline.py`, que roda as quatro etapas em ordem, mede o tempo de cada uma e para na primeira falha, e `.github/workflows/pipeline.yml`, disparado por `workflow_dispatch`, sem agendamento próprio, com as credenciais vindas dos secrets.

### Ajustes realizados

Antes de rodar, um teste só de leitura confirmou que os endpoints montados pelo código batem com os 1.782 gravados na Bronze. Depois a ingestão foi executada de verdade: 0 lotes gravados, 1.782 pulados, em menos de 1 segundo, e as contagens da Bronze não mudaram. O pipeline completo não foi executado localmente para não gravar dados novos do BCB fora da automação; a primeira execução completa será pelo GitHub Actions, depois que os secrets forem cadastrados. O campo `motivo` do workflow passa por variável de ambiente, e não direto no comando, para evitar injeção de comandos. Ficou registrada a limitação de que revisões do IBGE em anos já coletados não são buscadas de novo.

## Revisao da etapa 8: fontes de IPCA e cambio

Auditoria identificou que a Bronze historica foi carregada com IPCA SGS 433 e cambio SGS 1, embora o requisito informado pelo responsavel seja IPCA SIDRA/IBGE agregado 7060 variavel 63 e cambio SGS 10813. A ingestao foi ajustada para essas fontes. Os registros brutos antigos permanecem na Bronze por imutabilidade; a transformacao Silver passa a ignorar a serie SGS 433 e recria o fato IPCA a partir dos lotes SIDRA. A migration permite `fonte` IBGE em `bronze_macroeconomia`. A etapa 8 continua aberta ate aplicar a migration e executar a carga corrigida e a atualizacao Silver/Gold.

## Revisao da etapa 8: schemas, localidades e incrementalidade

### Objetivo e prompt fiel

O responsavel apontou que o enunciado exige schemas separados bronze, silver e gold; que as dimensoes de regiao, estado e municipio devem usar a API de Localidades do IBGE; e que a ingestao do IBGE deve ser incremental.

### Resposta e ajustes realizados

Foram atualizadas as consultas Python para usar os schemas bronze e silver. Foi criada migration que move as tabelas existentes para os novos schemas sem apagar seus registros e concede acesso ao papel `service_role`. Foi adicionada `bronze_localidades`, com snapshots append-only das regioes, estados e municipios por UF; os tres modulos de dimensao Silver passaram a derivar os registros do snapshot mais recente. A ingestao de populacao, PIB e IPCA exige `SUPABASE_DB_URL`, consulta os endpoints ja gravados e pula lotes existentes; snapshots de localidades sao atualizados a cada execucao para refletir alteracoes cadastrais. As migrations foram aplicadas e o pipeline foi executado com sucesso; a consulta de leitura confirmou 4 tabelas Bronze, 6 Silver e 3 Gold nos schemas corretos. Populacao/PIB pularam 594/1.188 lotes existentes; entraram 82 periodos mensais de IPCA SIDRA e 29 snapshots de Localidades. As dimensoes ficaram em 5 regioes, 27 UFs e 5.571 municipios. Silver processou 323.082 fatos municipais e 10.522 observacoes macro, sem payloads com falha. Gold foi atualizada com 5.571 indicadores, 5.570 posicoes e 204 meses. A automacao n8n segue pendente.

O responsavel informou que o horario semanal do workflow n8n sera definido posteriormente; a configuracao do agendamento fica pendente dessa definicao.
## Etapa 8 (parte 2): README final

### Objetivo

Transformar o README, que registrava o andamento das etapas, na página final do projeto, cobrindo o que o enunciado pede: problema, cliente, arquitetura, prints, link do app, como rodar e "Como usamos IA".

### Prompt ou resumo fiel do prompt

A Natasha pediu para comparar o README com o do Projeto 1 (repositório `nelsonlsneto/projeto_final_1`) e com o escopo do Projeto 2, listar o que faltava e reescrever seguindo o mesmo estilo.

### Resposta da IA

O README foi reescrito com: problema e cliente, explicação do cálculo do ranking, diagrama de arquitetura em Mermaid (o mesmo do SPEC), tabela de fontes e endpoints, modelo de dados, tratamento dos limites das APIs, automação com n8n e GitHub Actions, prints do dashboard, Top 10 atual com leitura e limitações, decisões técnicas, passo a passo para rodar, estrutura do repositório e a seção "Como usamos IA". Os números (contagens e Top 10) foram conferidos no banco antes de entrar no texto. O print da Visão geral foi tirado do app publicado.

### Ajustes realizados

Ficaram marcados com comentários `TODO` os lugares do print do n8n (depende da primeira execução bem-sucedida), dos prints das páginas Ranking e Contexto macro e do link do pitch. A limitação do PIB per capita em municípios de mineração, royalties e logística foi registrada na seção de limitações. O filtro por região será citado quando entrar no dashboard.

## Dashboard: filtro por região e PIB total

### Objetivo

Cumprir dois pontos do enunciado que faltavam no dashboard: filtro do ranking por região e exibição do PIB de cada município (só o PIB per capita aparecia).

### Prompt ou resumo fiel do prompt

A Natasha pediu para comparar o app publicado com o enunciado e, depois, para implementar o que faltava.

### Resposta da IA

A consulta `carregar_ranking` passou a trazer `pib_total` da `gold.indicadores_municipio`. A página Ranking ganhou o filtro "Região", derivado do 1º dígito do código IBGE do município (o papel `dashboard_ro` só lê a Gold, então não consulta as dimensões da Silver), e as colunas "Região" e "PIB (R$ bilhões)". Com uma região escolhida, o filtro de estado mostra só as UFs dela. A página foi testada com o `AppTest` do Streamlit contra o banco: sem erros, região Sul com 1.191 municípios e Sul + SC com 295.

### Ajustes realizados

O PIB vem do IBGE em mil reais e é mostrado em bilhões, com duas casas, para ficar legível na tabela.

## Pitch de 6 slides

### Objetivo

Montar a apresentação executiva pedida no enunciado: cliente e problema, como o Radar resolve, arquitetura, ranking e recomendação, uso de IA e próximos passos.

### Prompt ou resumo fiel do prompt

A Natasha pediu para adiantar o pitch seguindo o exemplo do Projeto 1 (`nelsonlsneto/projeto_final_1`, `docs/apresentacao/Radar_Legislativo_Pitch.pptx`). Depois, pediu para reforçar o slide do ranking.

### Resposta da IA

A IA leu o pitch do Projeto 1 e repetiu o estilo (fundo azul-marinho, cards arredondados, números de destaque, slides escuros e claros alternados), trocando o verde pelo azul do dashboard. Os 6 slides seguem a ordem do enunciado e têm roteiro de fala nas anotações. Os números vieram do banco e do dashboard publicado. Cada slide foi renderizado no PowerPoint para conferir texto cortado ou sobreposto.

### Ajustes realizados

O slide do ranking foi refeito para responder às perguntas-guia do enunciado: mostra as 5 primeiras cidades do ranking, marca com "checar renda" as que têm PIB per capita puxado por petróleo ou mineração (Maricá, Parauapebas e Canaã dos Carajás), sem tirá-las da lista, e traz uma conclusão sobre o momento econômico (Selic, IPCA e dólar). A Natasha confirmou o nome do grupo (Pipe Crew).

## requirements.txt

### Objetivo

Cumprir o item da etapa 8 do enunciado que pede um `requirements.txt` com as bibliotecas usadas, sem abandonar o UV.

### Prompt ou resumo fiel do prompt

A Natasha autorizou criar o `requirements.txt`, que o `agents.md` e o `spec.md` proibiam.

### Resposta da IA

O arquivo foi gerado a partir do `uv.lock` com `uv export --format requirements-txt --no-hashes --no-dev`, então as versões são as mesmas do ambiente UV. A regra do `agents.md` (seção 7) e do `spec.md` (seção 14) passou de "nunca criar" para "não editar à mão; gerar de novo pelo `uv export` sempre que o `uv.lock` mudar". O README ganhou a alternativa `pip install -r requirements.txt`. A instalação foi testada com `pip` num ambiente limpo de Python 3.12: todos os pacotes instalaram, `pip check` sem conflitos e os módulos do pipeline importaram sem erro.

### Ajustes realizados

O UV continua sendo a fonte das dependências. O Streamlit Cloud prioriza o `uv.lock` quando os dois arquivos existem, então o deploy do dashboard não muda.

## Silver incremental para os fatos municipais

### Objetivo

Deixar o pipeline abaixo dos 15 minutos previstos no `prd.md`. Na primeira execução pelo n8n e pelo GitHub Actions, em 15/12, ele levou 19 minutos, sendo 17,6 só na Silver.

### Prompt ou resumo fiel do prompt

A Natasha aprovou o ajuste sugerido depois do teste do n8n: fazer a Silver pular a regravação dos fatos municipais quando não houver lote novo de população ou PIB.

### Resposta da IA

A IA encontrou a causa no log do Actions: a cada execução, a Silver relia os 1.782 lotes de população e PIB da Bronze e regravava as 323 mil linhas de `silver_fato_indicador_municipal`, mesmo sem dado novo. Rodando num servidor do GitHub nos Estados Unidos, com o banco em São Paulo, isso custava quase 18 minutos. A transformação passou a ler só os lotes Bronze gravados depois do mais recente já presente na Silver (`max(data_ingestao)`). A variável `SILVER_REPROCESSAR_TUDO=1` força a releitura completa quando for preciso.

### Ajustes realizados

Teste no banco: sem lote novo, a etapa Bronze → Silver caiu de cerca de 17 minutos para 28 segundos, e os 323.082 fatos continuaram iguais. Simulando um corte de data anterior, o filtro pegou os 122 lotes de PIB gravados depois dele. Com a variável ligada, a releitura completa volta a acontecer. A Silver macro não mudou: ela já é pequena (10 mil linhas) e precisa ser recriada por causa da troca de fonte do IPCA.

## Etapa 8: teste do n8n e fechamento

### Objetivo

Rodar o workflow do n8n de ponta a ponta, registrar a execução no README e fechar as etapas 8 e 9 do `plan.md`.

### Prompt ou resumo fiel do prompt

A Natasha importou o workflow no n8n e pediu ajuda para configurar as credenciais (Postgres do Supabase e token do GitHub), acompanhar a execução e validar o resultado.

### Resposta da IA

A IA indicou os campos da credencial Postgres (Session pooler do Supabase, SSL Require com "Ignore SSL Issues", porque o n8n não reconhece o certificado do Supabase) e do Header Auth do GitHub (`Authorization: Bearer <token>`, token clássico com `repo` e `workflow`), sem que nenhum segredo passasse pelo chat. Durante a execução, acompanhou o GitHub Actions e o banco. A primeira execução completa terminou com sucesso em 19 minutos. Ao medir de novo, o pipeline falhou na ingestão do BCB: a SGS responde 404 "Value(s) not found" quando a janela pedida ainda não tem cotação (aconteceria toda segunda de manhã). A correção passou a tratar esse 404 como "sem dado novo"; uma série inexistente continua sendo erro.

### Ajustes realizados

Com a Silver incremental (PR anterior) e a correção do BCB, o pipeline completo rodou no Actions em 3,7 minutos. O README ganhou os prints das duas execuções do n8n (completa e sem dados novos), e o `plan.md` marcou as etapas 8 e 9 com a revisão dos critérios de sucesso do PRD.

## Teste do projeto do zero

### Objetivo

Garantir que qualquer pessoa que clonar o repositório consiga rodar tudo seguindo o README.

### Prompt ou resumo fiel do prompt

A Natasha perguntou se alguém que baixar o projeto do GitHub consegue rodar tudo certinho.

### Resposta da IA

A IA clonou o repositório numa pasta limpa, instalou com `uv sync`, aplicou as 7 migrations em um Postgres vazio criado só para o teste (com os papéis `service_role`, `anon` e `authenticated`, que o Supabase já tem) e rodou o pipeline e as páginas do dashboard. Apareceram dois problemas que o nosso banco escondia, porque já tinha dados: a consulta da Selic de 2010 a 2018 hoje volta 304 sem corpo, o que travava a primeira carga, e as páginas Visão geral e Contexto macro quebravam com a Gold vazia.

### Ajustes realizados

As janelas do BCB passaram de 9 para 5 anos (as 8 janelas funcionaram), e as duas páginas mostram um aviso pedindo para rodar o pipeline quando a Gold está vazia. Resultado do segundo teste do zero: pipeline completo em 6 minutos, com os mesmos números do Supabase (594 e 1.188 lotes, 323.082 fatos municipais, 5.570 municípios no ranking, mesmo Top 5) e as três páginas sem erro.

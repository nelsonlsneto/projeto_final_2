# Plano de execução do Radar de Expansão

As etapas devem ser executadas na ordem abaixo. Ao concluir uma etapa, marque sua caixa como `[x]` e encerre o trabalho. A etapa seguinte só deve começar após o responsável dizer **“pode seguir”**.

## Etapas

- [x] **Etapa 1 — Planejamento:** registrar a sequência de trabalho e a regra de execução por etapas em `plan.md` e `agents.md`.
- [x] **Etapa 2 — Preparação do projeto:** preparar o ambiente UV e suas dependências, configurar a conexão segura com o Supabase e conferir a estrutura existente, sem alterar decisões de produto ou metodologia.
- [x] **Etapa 3 — Ingestão de dados do IBGE:** população e PIB municipal coletados por ano e UF e persistidos nas tabelas Bronze, preservando os JSONs completos.
- [x] **Etapa 4 — Ingestão de dados do Banco Central:** implementar chamadas com `requests`, tratamento básico de erros e persistência imutável das respostas JSON completas com metadados nas tabelas Bronze do Supabase, seguindo a SPEC.
- [x] **Etapa 5 — Transformação Bronze para Silver:** transformar os JSONs em tabelas organizadas no modelo estrela, com tipos, nulos, códigos padronizados e remoção de duplicados conforme a SPEC. Implementar um arquivo Python por tabela Silver, com utilitários separados e orquestrador.
- [x] **Etapa 6 — Transformação Silver para Gold:** criar `gold.indicadores_municipio`, `gold.ranking_expansao` e `gold.contexto_macro`, conforme a SPEC. Implementar um arquivo Python por tabela Gold, com utilitários separados e orquestrador. Calcular ranking apenas com fórmulas e pesos aprovados no PRD, usando as definições de percentil e empate documentadas na SPEC. Consolidar Selic e câmbio diários pela média mensal aprovada. Não implementar faixas de classificação sem aprovação explícita.
- [x] **Etapa 7 — Dashboard Streamlit:** apresentar visão geral, ranking e contexto macroeconômico conforme o PRD e a SPEC.
- [x] **Etapa 8 — Atualização e orquestração:** configurar as atualizações incrementais e a orquestração prevista no projeto, preservando os dados brutos históricos.
- [x] **Etapa 9 — Documentação e revisão final:** atualizar a documentação estrutural necessária e revisar o fluxo completo e os critérios de sucesso definidos no PRD.

## Registro de conclusão

Ao terminar uma etapa, atualizar sua caixa para `[x]`, registrar aqui um resumo conciso do que foi concluído e parar. Aguardar **“pode seguir”** antes de iniciar a próxima etapa.

| Etapa | Resumo da conclusão |
|---|---|
| 1 | Criado o plano sequencial e adicionada em `agents.md` a regra de execução de uma etapa por vez. |
| 2 | Criados `pyproject.toml`, `uv.lock`, `.env.example` e `.gitignore`; sincronizadas as dependências aprovadas na SPEC com Python 3.12. Configurados `SUPABASE_URL` e o campo local vazio para a chave secreta; o servidor MCP Supabase foi autenticado e o banco consultado, sem tabelas nas schemas `public` e `gold`. |
| 3 | Coletados e persistidos 594 lotes de população (2001–2026) e 1.188 lotes de PIB total e per capita (2002–2023) nas tabelas Bronze do Supabase. Contagens conferidas no banco. |
| 4 | Criada a tabela `public.bronze_macroeconomia` e implementada a ingestão incremental SGS das séries Selic (432), IPCA (433) e câmbio (1), em janelas de até nove anos. Carga inicial desde 01/01/2010 persistiu 6 respostas JSON completas: 6.184 observações de Selic, 202 de IPCA e 4.250 de câmbio; contagens conferidas no Supabase. |
| 5 | Criadas as seis tabelas Silver do modelo estrela e seus módulos Python individuais. Transformação idempotente executada: 5 regiões, 27 UFs, 5.571 municípios, 6.193 datas, 323.082 fatos municipais e 10.636 observações macro; zero payloads com falha. Contagens conferidas no Supabase. |
| 6 | Criadas as três tabelas Gold e seus módulos Python individuais. Gerados indicadores para 5.571 municípios com população de 2026 e PIB de 2023; crescimento calculado desde 2021. O ranking linear por percentis contém 5.570 municípios elegíveis, com posições competitivas para empates. O contexto macro contém 204 meses; Selic e câmbio usam média mensal e IPCA mantém o valor mensal. Contagens e intervalos conferidos no Supabase. |
| 7 | Criado o dashboard Streamlit multipágina em `src/app/` (Visão geral, Ranking e Contexto macro), lendo apenas as tabelas Gold com um papel de banco somente leitura (`dashboard_ro`). Publicado no Streamlit Community Cloud: https://radar-expansao-main.streamlit.app. A UF é derivada dos dois primeiros dígitos do código IBGE do município. |
| 8 | Workflow n8n (`n8n/workflow_radar_expansao.json`) agenda toda segunda às 6h, compara o último período salvo na Bronze com o mais recente das APIs do IBGE e do BCB e, havendo dado novo, dispara o `pipeline.yml` no GitHub Actions, acompanha a execução e confere a Gold. Primeira execução completa em 15/12/2026 (19 min). Ajustes: Silver municipal incremental pela data de ingestão e janela SGS vazia (404) tratada como sem dado novo. Pipeline completo no Actions caiu para 3,7 min. |
| 9 | README final com arquitetura, fontes, ranking, prints do dashboard e do n8n, link público e uso de IA; pitch de 6 slides em `docs/apresentacao/`; `requirements.txt` gerado do `uv.lock`. Critérios do PRD: pipeline sem intervenção manual (n8n + Actions), dados atualizados automaticamente, ranking reproduzível pela Gold, Top 10 e dashboard publicados, atualização completa em 3,7 min (meta: menos de 15). |
### Revisao da etapa 8

A auditoria dos consumidores de APIs encontrou IPCA antigo no BCB SGS 433 e dolar no SGS 1. Conforme instrucao do responsavel, a fonte correta e SIDRA/IBGE agregado 7060 variavel 63 para IPCA e SGS 10813 para dolar. O codigo foi ajustado e a migration da Bronze aceita registros com fonte IBGE. Registros brutos anteriores nao serao apagados. Migrations aplicadas e pipeline executado em 2026-12-09: 82 lotes SIDRA para IPCA, 29 snapshots de localidades; Bronze para Silver e Silver para Gold concluiram sem falhas. A etapa 8 segue aberta para exportar/configurar o workflow n8n; o responsavel definiu que o horario semanal sera informado posteriormente.

### Revisao adicional da etapa 8: schemas, localidades e incrementalidade

A pedido do responsavel, foram preparados: schemas PostgreSQL `bronze` e `silver` com migration que move as tabelas existentes sem excluir linhas; nova tabela Bronze de snapshots da API de Localidades; dimensoes Silver de regiao, estado e municipio derivadas desses snapshots; e exigencia de `SUPABASE_DB_URL` para impedir que a ingestao IBGE desative a verificacao de endpoints e baixe lotes antigos novamente. Migrations aplicadas e pipeline executado com sucesso em 2026-12-09. Foram confirmados 4 tabelas Bronze, 6 Silver e 3 Gold nos schemas proprios; os registros historicos da Bronze foram preservados. A etapa 8 segue aberta para concluir a orquestracao n8n prevista na SPEC; o horario semanal sera definido posteriormente pelo responsavel.

### Execucao e verificacao Supabase (2026-12-09)

As migrations de fonte macro e separacao dos schemas foram aplicadas. O pipeline terminou com codigo 0 em 197,9 s. Populacao e PIB: 594 e 1.188 lotes existentes pulados; IPCA SIDRA: 82 lotes novos; Localidades: 29 snapshots; BCB: 3 janelas novas (Selic e SGS 10813). Silver: 5 regioes, 27 estados, 5.571 municipios, 323.082 fatos municipais e zero payloads com falha. Macro Silver: IPCA 82 observacoes (2020-01 a 2026-10), cambio 4.253 (2010-01 a 2026-12-09), Selic 6.187. Gold: 5.571 indicadores, 5.570 municipios no ranking, 204 meses macro. Consulta de leitura confirmou schemas Bronze (4 tabelas), Silver (6) e Gold (3); registros BCB antigos SGS 433 e 1 continuam na Bronze sem alimentar os fatos Gold/Silver dos indicadores corrigidos.
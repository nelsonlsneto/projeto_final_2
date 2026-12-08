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
- [ ] **Etapa 8 — Atualização e orquestração:** configurar as atualizações incrementais e a orquestração prevista no projeto, preservando os dados brutos históricos.
- [ ] **Etapa 9 — Documentação e revisão final:** atualizar a documentação estrutural necessária e revisar o fluxo completo e os critérios de sucesso definidos no PRD.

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
| 7 | Criado o dashboard Streamlit multipágina em `src/app/` (Visão geral, Ranking e Contexto macro), lendo apenas as tabelas Gold com um papel de banco somente leitura (`dashboard_ro`). Publicado no Streamlit Community Cloud: https://radar-expansao-pi2.streamlit.app. A UF é derivada dos dois primeiros dígitos do código IBGE do município. |
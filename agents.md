# AGENTS.MD

Este documento define as regras obrigatórias para agentes de IA que atuarem neste repositório.

---

# 1. Prioridade dos Documentos

A IA deve seguir a seguinte ordem:

1. prd.md
2. spec.md
3. agents.md

Em caso de conflito, o PRD prevalece.

Se o PRD ou o SPEC não definir uma decisão necessária de produto ou metodologia, não inventar a regra. Perguntar ao responsável antes de implementá-la. Recomendações podem ser apresentadas como propostas, mas não devem ser tratadas como decisões aprovadas.

---

# 2. Contexto do Projeto

O projeto implementa um sistema de inteligência para expansão de uma rede de escolas de idiomas.

O objetivo principal é identificar os municípios brasileiros com maior potencial para abertura de novas unidades utilizando dados públicos do IBGE e Banco Central.

Toda implementação deve contribuir direta ou indiretamente para esse objetivo.

---

# 3. Estrutura do Repositório

radar-expansao/

├── README.md

├── prd.md

├── spec.md

├── agents.md

├── pyproject.toml

├── uv.lock

├── .env.example

├── .gitignore

├── prompts/

├── src/

│ ├── ingestao/

│ ├── transformacao/

│ ├── app/

│ └── utils/

│

├── data/

│ ├── bronze/

│ ├── silver/

│ └── gold/

│

├── tests/

├── n8n/

└── docs/

---

# 4. Convenções de Nomenclatura

## Arquivos

Utilizar snake_case.

Exemplos:

- carregar_populacao.py
- carregar_pib.py
- gerar_ranking.py

---

## Funções

Utilizar snake_case.

Exemplos:

- calcular_score()
- processar_populacao()

---

## Classes

Utilizar PascalCase.

Exemplos:

- IbgeClient
- BancoCentralClient

---

## Tabelas

Formato:

Bronze usa `bronze.<entidade>`, Silver usa `silver.<entidade>` e Gold usa `gold.<entidade>`, conforme a SPEC.

Exemplos:

- bronze_populacao
- silver_pib
- gold.indicadores_municipio
- gold.ranking_expansao
- gold.contexto_macro

---

## Colunas

Formato:

snake_case

Exemplos:

- codigo_municipio
- pib_per_capita
- crescimento_populacional

---

# 5. O que a IA Deve Fazer Sempre

- Ler prd.md antes de qualquer implementação.
- Ler spec.md antes de alterar arquitetura.
- Seguir as fórmulas, pesos e definições aprovados no PRD e no SPEC.
- Registrar no código ou na documentação as suposições técnicas necessárias; decisões de produto ou metodologia não podem ser presumidas.
- Utilizar tipagem estática quando possível.
- Adicionar docstrings.
- Implementar logs.
- Tratar erros de integração.
- Utilizar o Supabase PostgreSQL como destino persistente das camadas Bronze, Silver e Gold, conforme a SPEC.
- Utilizar caminhos relativos.
- Manter compatibilidade com Streamlit.
- Atualizar documentação quando houver alteração estrutural.
- Implementar cada transformação de tabela Silver e Gold em seu próprio arquivo Python; manter a orquestração e utilitários compartilhados em arquivos separados.

---

# 6. O que a IA Nunca Deve Fazer

- Apagar dados da camada Bronze.
- Sobrescrever ou descartar registros brutos já coletados; novas coletas devem preservar o histórico.
- Alterar pesos do ranking sem atualizar o PRD.
- Implementar pesos, indicadores, critérios de classificação ou fórmulas que não estejam aprovados no PRD.
- Alterar estruturas da Gold sem atualizar o SPEC.
- Inserir senhas ou tokens no código.
- Utilizar caminhos absolutos.
- Ignorar tratamento de dados nulos.
- Modificar o modelo de dados sem justificativa técnica.

---

# 7. Gerenciamento de Dependências

O projeto utiliza UV.

A IA deve:

- Utilizar pyproject.toml como fonte de dependências.
- Não editar o requirements.txt à mão. Ele existe porque o enunciado exige, mas é gerado a partir do `uv.lock` com `uv export --format requirements-txt --no-hashes --no-dev -o requirements.txt`. Sempre que o `uv.lock` mudar, gerar o arquivo de novo com esse comando.
- Atualizar uv.lock sempre que novas dependências forem adicionadas.
- Executar scripts e ferramentas Python do projeto através de `uv run`.
- Nunca instalar pacotes diretamente na máquina. Se uma dependência nova for necessária, adicioná-la e instalá-la somente usando UV, mantendo `pyproject.toml` e `uv.lock` atualizados.

---

# 8. Segurança e Segredos

- Nunca ler, exibir, copiar, registrar ou commitar o arquivo `.env`.
- Manter chaves, tokens e outros segredos somente no arquivo `.env`; nunca inseri-los no código, em documentação ou em registros de prompts.
- O `.env.example` pode conter os nomes das variáveis necessárias, mas nunca seus valores reais.
- Não incluir valores secretos em logs, mensagens de erro, saídas de comandos ou commits.

---

# 9. Qualidade de Código

Todo código produzido deve:

- Seguir PEP8.
- Possuir logging.
- Possuir tratamento de exceções.
- Ser modular.
- Evitar duplicação.
- Conter responsabilidades bem definidas.

---

# 10. Convenção de Commits

Formato:

tipo: descrição

Exemplos:

feat: implementa ingestão da população ibge

feat: cria dashboard streamlit

fix: corrige tratamento de nulos

docs: atualiza spec

refactor: reorganiza camada silver

test: adiciona testes do ranking

chore: atualiza dependências

---

# 11. Registro de Prompts

Registrar na pasta `prompts/` os prompts que definam ou alterem decisões de produto, metodologia, arquitetura ou comportamento do sistema. Não é necessário registrar pedidos rotineiros de edição de código.

Manter `prompts/registro_do_projeto.md` atualizado durante o projeto. Ao concluir cada etapa de `plan.md`, registrar o objetivo e um resumo fiel do prompt, a resposta da IA e os ajustes realizados, mesmo quando o trabalho for principalmente de preparação técnica ou documentação.

Formato:

- objetivo
- prompt ou resumo fiel do prompt
- resposta da IA
- ajustes realizados

Não incluir senhas, tokens ou outros segredos nos registros.

---

# 12. Execução por Etapas

- Seguir as etapas na ordem definida em `plan.md`.
- Trabalhar em apenas uma etapa por vez.
- Ao concluir uma etapa, marcar `[x]` na caixa correspondente em `plan.md` e registrar um resumo da conclusão.
- Depois de concluir uma etapa, parar e aguardar o responsável dizer **“pode seguir”** antes de iniciar a próxima.
- Não iniciar etapas futuras no mesmo turno, mesmo que pareçam depender apenas de trabalho técnico.

---

# 13. Regra Principal

Qualquer decisão técnica deve ajudar a responder a seguinte pergunta:

"Quais municípios brasileiros possuem maior potencial para abertura de novas escolas de idiomas?"

# PRD - Radar de Expansão para Rede de Escolas de Idiomas

## 1. Visão Geral

A Bússola Pública desenvolverá o Radar de Expansão, uma plataforma de inteligência territorial que identifica os melhores municípios brasileiros para abertura de novas unidades de uma rede de escolas de idiomas.

O sistema utilizará dados públicos do IBGE e do Banco Central para transformar dados demográficos e econômicos em um ranking de oportunidades de expansão.

O objetivo é substituir decisões baseadas em percepção por decisões orientadas por dados.

---

# 2. Cliente

## Cliente

Rede nacional de escolas de idiomas.

## Segmento

Educação complementar e ensino de idiomas.

## Público-alvo

- Crianças e adolescentes em idade escolar
- Universitários
- Profissionais em desenvolvimento de carreira
- Pessoas interessadas em viagens e intercâmbio

## Usuário principal

A Diretoria é o usuário principal do Radar e utilizará os resultados para apoiar decisões de expansão.

---

# 3. Problema de Negócio

Atualmente a expansão da rede depende principalmente da percepção da equipe comercial e de oportunidades pontuais identificadas por franqueados.

Esse processo apresenta riscos:

- Falta de critérios padronizados;
- Alto esforço de pesquisa;
- Dificuldade para comparar cidades;
- Decisões influenciadas por opinião;
- Baixo aproveitamento dos dados públicos disponíveis.

A empresa deseja criar um processo sistemático para identificar municípios com maior potencial de mercado.

---

# 4. Objetivo do Produto

Criar uma solução que:

1. Coleta dados do IBGE e Banco Central.
2. Organiza os dados em um Lakehouse.
3. Calcula indicadores relevantes para o setor educacional.
4. Produz um ranking de municípios.
5. Disponibiliza os resultados em um dashboard Streamlit.

---

# 5. Perguntas de Negócio

O sistema deverá responder:

## Mercado Potencial

- Quais municípios possuem maior potencial para abertura de uma nova escola de idiomas?
- Quais são os 10 melhores municípios para expansão no próximo ano?
- Quais estados concentram as melhores oportunidades?

## Demografia

- Quais municípios possuem população acima de 100 mil habitantes?
- Quais cidades mais cresceram nos últimos anos?
- Quais municípios apresentam crescimento populacional consistente?

Para este produto, “próximo ano” significa os próximos 12 meses como horizonte de planejamento da decisão. Isso não implica previsão de indicadores ou de resultados futuros. A análise de crescimento populacional considera os últimos 5 anos.

## Economia

- Quais municípios possuem maior PIB per capita?
- Quais cidades combinam alta renda e crescimento populacional?

## Cenário Econômico

- A Selic favorece ou dificulta investimentos em expansão?
- O IPCA está acelerando ou desacelerando?
- O cenário econômico sugere expansão imediata ou maior cautela?

---

# 6. Critérios do Ranking

Os pesos foram redistribuídos proporcionalmente entre os três indicadores municipais para somarem 100%, mantendo a proporção original de 35:25:30.

## População Total (38,89%)

Escolas de idiomas dependem de uma base mínima de potenciais alunos.

Quanto maior a população, maior o público potencial.

---

## Crescimento Populacional (27,78%)

Municípios em crescimento tendem a gerar aumento da demanda por serviços educacionais.

---

## PIB Per Capita (33,33%)

Cursos de idiomas são serviços de compra recorrente.

Municípios com maior renda tendem a apresentar maior capacidade de investimento em educação complementar.

---

## Contexto Econômico Nacional

Composto por:

- Selic
- IPCA
- Dólar comercial

Esses indicadores serão apresentados como contexto para apoiar a leitura do cenário econômico nacional. Como têm o mesmo valor para todos os municípios, não compõem o score nem alteram a ordem do ranking.

---

# 7. Fórmula do Ranking

Score Final =

0.3889 × Score População

+

0.2778 × Score Crescimento Populacional

+

0.3333 × Score PIB Per Capita

Todos os indicadores serão normalizados entre 0 e 100.

Municípios sem um ou mais dos três indicadores municipais permanecem na tabela de indicadores com o campo ausente nulo e não recebem posição no ranking até que tenham os três critérios disponíveis.

O ranking é uma comparação baseada nos indicadores públicos definidos neste documento. Deve apoiar a triagem de municípios para análise de expansão; não representa previsão de receita nem garante retorno. Como o escopo não inclui dados de concorrência, imobiliários ou privados da rede, uma decisão de abertura pode exigir análises complementares.

### Sugestão de classificação do ranking

Como proposta para avaliação, os municípios podem ser classificados em três faixas relativas ao conjunto analisado:

- **Alta prioridade:** quintil superior do score final;
- **Prioridade intermediária:** três quintis centrais;
- **Baixa prioridade:** quintil inferior.

Essa classificação acompanha a distribuição dos resultados e evita definir limites absolutos sem dados históricos. É uma sugestão, não uma regra aprovada; os critérios de cálculo e eventuais faixas deverão ser definidos antes da implementação.

---

# 8. Escopo

## Dentro do Escopo

- Integração com API do IBGE
- Integração com API do Banco Central
- Arquitetura Lakehouse
- Ranking automático de municípios
- Dashboard Streamlit
- Atualizações periódicas
- Exportação do ranking

## Fora do Escopo

- Machine Learning
- Dados privados da empresa
- Dados de concorrentes
- Dados imobiliários
- Previsão de receita
- Georreferenciamento detalhado

---

# 9. Critérios de Sucesso

O projeto será considerado bem-sucedido quando:

- O pipeline executar sem intervenção manual;
- Os dados forem atualizados automaticamente;
- O ranking for gerado de forma reproduzível;
- O usuário conseguir visualizar os Top 10 municípios;
- O dashboard estiver disponível para consulta;
- O tempo de atualização completa for inferior a 15 minutos.

Os critérios acima são mantidos como definidos para este projeto de treino. Não há metas adicionais de cobertura, atualização ou disponibilidade definidas neste momento.

---

# 10. Benefício Esperado

Reduzir a subjetividade das decisões de expansão e ajudar a Diretoria a identificar municípios que merecem análise complementar, utilizando dados públicos e atualizados.

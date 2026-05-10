# Plano Tecnico - SteamDB API e Banco

## Diagnostico atual (medido no banco)
- ItensDB: 8546 linhas.
- InventarioItens: 435 linhas.
- tracking: 69135 linhas.
- Itens sem idApi: 6.
- Nomes duplicados em ItensDB: 20 nomes.
- Indices customizados: nenhum.

## Objetivo da proxima fase
Evoluir de monitoramento apenas do estoque para monitoramento de mercado (watchlist), com mais confiabilidade, melhor performance de consulta e base historica pronta para score de oportunidade.

## Decisoes alinhadas para as proximas etapas
- Interface web local simples para operar watchlist e consulta de dados no proprio SQLite.
- Ciclo de backup semanal (com backup extra antes de migracoes).
- Documentacao final deve incluir toda logica de negocio aplicada (regras de score, thresholds, fluxo de aprovacao de ordens e limites diarios).
- Etapa penultima: diagrama de banco incluindo descricao de todos os indices e para qual consulta cada indice foi criado.
- Etapa final: documentacao completa da estrutura de codigo + logica de negocio.
- Fluxo de ordens de compra/venda deve ter aprovacao manual obrigatoria antes do envio.
- Limite operacional de vendas: teto diario de R$ 2.000 em valor anunciado.

## Fase 1 - Higiene e seguranca (alta prioridade)

1. Remover segredos hardcoded
- Mover API key para variavel de ambiente em steam.env.
- Carregar variaveis com dotenv no inicio dos scripts.
- Falhar cedo se variavel obrigatoria nao existir.

2. Eliminar caminhos absolutos
- Substituir caminhos fixos por caminho relativo ao diretorio do projeto.
- Exemplo: usar Path(__file__).resolve().parent / "SteamDB.db".

3. Corrigir SQL inseguro
- Trocar f-strings SQL por query parametrizada para updates/selects.
- Principalmente no update de idApi e updates do inventario.

4. Corrigir bug de escrita em update_inv.py
- Ajustar trecho onde existe atribuicao em self.cur.execute, hoje nao executa SQL.
- Garantir uso de cursor local com cur.execute(...).

## Fase 2 - Ajustes de schema e performance (alta prioridade)

1. Criar indices no SQLite
Executar em migracao SQL:
CREATE INDEX IF NOT EXISTS idx_itensdb_nomeitem ON ItensDB(nomeitem);
CREATE INDEX IF NOT EXISTS idx_itensdb_idApi ON ItensDB(idApi);
CREATE INDEX IF NOT EXISTS idx_inventario_iditemdb ON InventarioItens(iditemdb);
CREATE INDEX IF NOT EXISTS idx_inventario_status ON InventarioItens(Status);
CREATE INDEX IF NOT EXISTS idx_tracking_idsteam_date ON tracking(ID_steam, date_t);

2. Evitar duplicidade em ItensDB
- Antes de adicionar restricao, deduplicar mantendo menor id por nomeitem.
- Depois adicionar indice unico:
CREATE UNIQUE INDEX IF NOT EXISTS uq_itensdb_nomeitem ON ItensDB(nomeitem);

3. Normalizar data de tracking
- Atualmente date_t esta em formato texto dd/mm/yyyy.
- Migrar para formato ISO yyyy-mm-dd para melhor filtro e ordenacao.
- Opcao: criar coluna date_iso e preencher gradualmente.

4. Integridade referencial
- Ativar PRAGMA foreign_keys = ON nas conexoes.
- Garantir FK logica entre:
  - InventarioItens.iditemdb -> ItensDB.id
  - tracking.ID_steam -> ItensDB.id

## Fase 3 - Expansao de cobertura de mercado (core da sua ideia)

1. Criar tabela de monitoramento de mercado
Tabela sugerida: MarketWatch
- id
- item_id (FK para ItensDB.id)
- source (steam_market)
- is_active
- prioridade
- created_at
- updated_at

2. Criar tabela de snapshots de mercado
Tabela sugerida: MarketSnapshot
- id
- item_id (FK)
- collected_at (timestamp)
- buy_price
- sell_price
- spread_abs
- spread_pct
- buy_volume
- sell_volume
- status_coleta
- erro

3. Popular watchlist alem do estoque
- Regras iniciais:
  - Categoria alvo (ex.: stickers, cases, agents).
  - Faixa de preco.
  - Liquidez minima.
  - Lista manual de itens estrategicos.

4. Coletor em lote
- Processar itens da watchlist em lotes pequenos.
- Retry com backoff em falha de rede/API.
- Gravar status da coleta por item.

## Fase 4 - API de leitura e score (media prioridade)

1. Expor API local para consulta
- Endpoints iniciais:
  - GET /items
  - GET /items/{id}/latest
  - GET /items/{id}/history
  - GET /opportunities

2. Criar score de oportunidade
Score base:
- Liquidez: peso 35%
- Spread: peso 25%
- Momentum de preco: peso 20%
- Volatilidade controlada: peso 20%

3. Persistir score diario
Tabela sugerida: OpportunityScore
- id
- item_id
- score
- component_liquidez
- component_spread
- component_momentum
- component_volatilidade
- generated_at

## Fase 5 - Operacao e observabilidade (media prioridade)

1. Logging estruturado
- Log por item: sucesso, erro, latencia, codigo HTTP.

2. Metricas de execucao
- Total itens processados.
- Taxa de sucesso.
- Tempo medio por item.
- Erros por tipo.

3. Agendamento
- Rodar coleta em intervalos fixos (ex.: 30 min) com job scheduler.

## Ordem recomendada de implementacao (sprint curto)

Semana 1
1. Fase 1 completa.
2. Indices da Fase 2.
3. Deduplicacao e restricao unica em ItensDB.

Semana 2
1. Tabelas MarketWatch e MarketSnapshot.
2. Coleta em lote para watchlist.
3. Endpoint de leitura latest/history.

## Checklist de codigo por arquivo atual

inject_bdsteam.py
- Carregar .env corretamente.
- Remover API key hardcoded.
- Parametrizar SQL de update idApi.
- Usar caminho de banco relativo.
- Separar classe em funcoes menores.

update_inv.py
- Corrigir bug de execute.
- Parametrizar toda query.
- Melhorar tratamento de erro por item.
- Commit em bloco (ou lote), nao a cada item.
- Usar timeout e retry para requests.

## Resultado esperado apos essa evolucao
- Banco mais rapido e consistente.
- Menos risco de falha e de dados inconsistentes.
- Cobertura de mercado para alem do estoque.
- Base pronta para ranking de oportunidades e decisao de compra/venda.

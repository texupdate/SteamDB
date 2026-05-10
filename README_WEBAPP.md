# Interface Web Local - SteamDB

Interface web em FastAPI para gerenciamento de watchlist e monitoramento de preços do mercado Steam.

## Iniciar o Servidor

```bash
cd C:\Documentos\GitHub\Git_tex\SteamDB
python run_webapp.py
```

Acesse: **http://127.0.0.1:8000**

---

## Páginas

### 📊 **Dashboard (Início)**
- Estatísticas gerais: total de itens no catálogo, itens na watchlist, snapshots coletados, inventário
- Links rápidos para principais funcionalidades

### 🔍 **Watchlist**
- Lista todos os itens monitorados com seus últimos preços de compra/venda
- **Ações disponíveis:**
  - Ativar/Pausar monitoramento individual de item
  - Ajustar prioridade de coleta (1-999)
  - Ver histórico de preços clicando no nome do item
- **Prioridade:** itens com menor número são coletados primeiro
  - 1-50: Alta prioridade (itens com alta liquidez)
  - 51-100: Prioridade normal (padrão)
  - 101+: Baixa prioridade

### 🔎 **Buscar Itens**
- Pesquisa no catálogo completo de 8.526 itens
- Adicionar/remover itens da watchlist
- Definir prioridade ao adicionar

### ⚡ **Coletar Preços**
- **Coleta automática:** executa ao iniciar o servidor
- **Coleta manual:** botão para executar sob demanda
- Mostra status em tempo real (polling a cada 2 segundos)
- Exibe resultado/erros da última execução
- Timeout de 5 minutos

### 📦 **Inventário**
- Visualização do inventário pessoal
- **Nota:** cada linha = uma compra individual (histórico)
- Valores de compra, mercado atual, target e venda

---

## Formato de Valores

Todos os valores monetários são exibidos no formato:
- **R$ 2,34** (vírgula como separador decimal, 2 casas)
- Valores `NULL` aparecem como "—"

---

## Coleta Automática

1. **Na inicialização:** o servidor dispara `collect_market_watch.py` em background
2. **Duração:** 30 segundos a 5 minutos (depende da qtd de itens ativos)
3. **Processo:**
   - Lê itens ativos da tabela `MarketWatch` (ordenados por prioridade)
   - Consulta API Steam para cada item
   - Salva snapshots na tabela `MarketSnapshot`
   - Calcula spread absoluto e percentual

---

## Estrutura de Arquivos

```
SteamDB/
├── run_webapp.py              # Script de entrada
├── webapp/
│   ├── main.py                # FastAPI: rotas e lógica
│   ├── db.py                  # Context manager SQLite
│   ├── static/
│   │   └── style.css          # Estilos (tema dark Steam)
│   └── templates/
│       ├── base.html          # Layout base com nav
│       ├── index.html         # Dashboard
│       ├── watchlist.html     # Gerenciamento de watchlist
│       ├── items_search.html  # Busca e adição de itens
│       ├── collect.html       # Página de coleta manual
│       ├── item_history.html  # Histórico de snapshots
│       └── inventario.html    # Visualização do inventário
```

---

## APIs REST

### Coleta Manual

**POST `/collect/run`**  
Dispara coleta em background. Retorna 409 se já estiver rodando.

**GET `/collect/status`**  
Retorna JSON com status da coleta:
```json
{
  "rodando": false,
  "ultima_execucao": "2026-04-24 15:30:00",
  "resultado": {
    "returncode": 0,
    "stdout": "...",
    "stderr": ""
  },
  "erro": null
}
```

---

## Próximas Funcionalidades

- [ ] KPIs de oportunidade (liquidez + spread + momentum + volatilidade)
- [ ] Sinais de compra/venda
- [ ] Fila de ordens com aprovação manual
- [ ] Limite diário de vendas (R$ 2.000)
- [ ] Dashboard consolidado do inventário (soma por item)

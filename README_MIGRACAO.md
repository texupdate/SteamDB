# Migracao de Banco - Fase 2

Este passo aplica melhorias de performance e integridade no banco SQLite do projeto.

## O que a migracao faz
- Cria backup automatico do arquivo SteamDB.db.
- Cria indices de consulta nas tabelas principais.
- Deduplica ItensDB por nomeitem.
- Atualiza referencias em InventarioItens e tracking para o item mantido.
- Cria indice unico em ItensDB(nomeitem) para impedir novas duplicatas.

## Arquivo
- Script: migrate_phase2_db.py
- Script: migrate_phase3_market_tables.py
- Script: collect_market_watch.py

## Execucao
No diretorio SteamDB:
- python migrate_phase2_db.py
- python migrate_phase3_market_tables.py
- python collect_market_watch.py --limit 50
- python collect_market_watch.py --dry-run --limit 10

## Saida esperada
- Nome do backup criado.
- Contagem antes/depois das tabelas.
- Quantos grupos duplicados foram tratados.
- Quantas referencias foram atualizadas.

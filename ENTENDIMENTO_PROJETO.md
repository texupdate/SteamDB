# Entendimento do Projeto SteamDB

## Visao Geral
O projeto SteamDB automatiza a coleta e a atualizacao de precos de itens do mercado da Steam (principalmente CS2/appid 730), salvando tudo em banco SQLite para analise historica e visualizacao em Power BI.

Ele parece dividido em duas etapas principais:
1. Cadastro e enriquecimento de itens (nome, link e item_nameid da Steam).
2. Atualizacao recorrente de valores de compra e venda para itens do inventario.

## Objetivo Pratico
A ideia central e manter uma base local de itens com:
- dados cadastrais do item;
- identificador de API da Steam (item_nameid);
- valores atuais de compra/venda;
- historico diario de precos para analise de tendencia.

## Arquivos e Papel de Cada Um

### README.md
Resumo extremamente curto do repositorio: "Steam values API".

### inject_bdsteam.py
Responsavel por cadastrar/enriquecer itens no banco:
- abre navegador via Playwright;
- faz login no Steam Market com credenciais de ambiente;
- pesquisa itens no appid 730;
- coleta nomes e links dos resultados por paginacao;
- grava novos itens na tabela ItensDB (evita duplicar por nome);
- para itens sem idApi, busca o HTML da pagina de mercado e extrai o item_nameid usando regex;
- atualiza o campo idApi na base.

Fluxo esperado do usuario:
- informar termo de pesquisa;
- informar categoria;
- confirmar autenticacao Steam (inclui 2FA).

### update_inv.py
Responsavel pela atualizacao de precos do inventario:
- le itens pendentes via join entre InventarioItens e ItensDB;
- para cada item com idApi, consulta endpoint itemordershistogram;
- extrai valor de venda e valor de compra (graficos sell/buy);
- atualiza InventarioItens (SteamValues e OrderValue);
- registra historico na tabela tracking com data.

## Modelo de Dados (inferido pelo codigo)
Tabelas utilizadas:
- ItensDB: cadastro de itens (nomeitem, linkacesso, categoria, idApi, id).
- InventarioItens: itens ativos para monitoramento (iditemdb, Status, SteamValues, OrderValue).
- tracking: historico temporal (ID_steam, date_t, order_val, liquid_val).

## Dependencias Tecnicas
- Python
- pandas
- requests
- playwright
- python-dotenv
- sqlite3 (padrao do Python)

## Entradas e Configuracoes
- steam.env: credenciais (USERSTEAM e PASSSTEAM).
- SteamDB.db: banco SQLite local.
- Relatorio Steam.pbix: camada de BI para visualizacao.

## O que o projeto entrega
- Base local atualizada com valores de mercado da Steam.
- Historico de preco para analise de oscilacao.
- Base pronta para dashboards no Power BI.

## Pontos de Atencao Identificados
1. Chave de API hardcoded em inject_bdsteam.py (risco de seguranca).
2. Caminhos absolutos antigos no Windows (Projeto Steam) podem quebrar em outra maquina.
3. Scripts sao interativos (input), dificultando automacao por agendamento.
4. Uso de headless=False exige interface grafica para coleta inicial.
5. README ainda nao documenta setup, fluxo operacional e troubleshooting.

## Resumo Final
O projeto funciona como um pipeline de monitoramento de mercado da Steam:
- primeiro cadastra e identifica itens;
- depois atualiza precos periodicamente;
- por fim, permite analise historica no Power BI.

Em outras palavras, e um coletor + atualizador + historico de precos para apoiar decisoes sobre inventario de itens Steam.

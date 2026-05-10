# Pesquisa - Steam API para envio de ordens (compra/venda)

## Objetivo
Verificar o que a Steam disponibiliza oficialmente para automatizar envio de ordens de compra e venda.

## Fontes consultadas
- https://partner.steamgames.com/doc/webapi_overview
- https://partner.steamgames.com/doc/features/inventory
- https://steamcommunity.com/dev

## Conclusao executiva
Para Community Market (ordens de compra/venda de itens no marketplace da Steam), nao ha endpoint oficial publico documentado no Steam Web API para envio de ordens em conta pessoal.

Em resumo:
- API oficial cobre varias interfaces de dados e servicos Steamworks.
- Steam Inventory Service cobre inventario e compra de itens do proprio jogo/app (item store), nao o fluxo geral de ordem no Community Market de conta pessoal.
- Para login de usuario, a Steam orienta OpenID (autenticacao), evitando uso de senha em terceiros.

## Implicacao para este projeto
Se quisermos operar compra/venda no Community Market, teremos duas opcoes de arquitetura:

1. Caminho oficial/suportado (recomendado para risco menor)
- Usar apenas funcionalidades oficialmente documentadas.
- Manter fluxo de decisao e aprovacao manual no sistema.
- Executar compra/venda manualmente no client/web Steam com suporte do nosso painel.

2. Caminho de automacao via sessao web (nao oficial)
- Simular navegacao/sessao autenticada e acionar endpoints web do marketplace.
- Requer manutencao alta (mudancas de frontend/anti-bot/cookies/2FA).
- Maior risco operacional e de bloqueio.

## Recomendacao tecnica
Adotar faseada:

Fase A (imediata)
- Implementar fila de ordens com aprovacao manual obrigatoria.
- Gerar ordens "prontas para envio" e registrar auditoria.
- Usuario executa envio manual na Steam.

Fase B (pesquisa controlada)
- Prova de conceito em ambiente separado para envio automatizado via sessao web, sem ativacao em producao.
- Adicionar controles de risco, limite diario, logs detalhados e kill-switch.

Fase C (decisao)
- Se estabilidade/risco aceitavel: habilitar envio automatizado apos aprovacao manual.
- Caso contrario: manter modo manual assistido.

## Requisitos de seguranca para qualquer caminho
- Nunca versionar credenciais/cookies no git.
- Guardar segredos em variaveis de ambiente locais e rotacionar periodicamente.
- Trilhas de auditoria de quem aprovou/enviou cada ordem.
- Limite diario de venda (R$ 2.000) aplicado antes do envio.

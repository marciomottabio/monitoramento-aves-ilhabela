# Monitoramento de Aves — Estuário da Barra Velha, Ilhabela

Dashboard público com atualização automática a partir de `dados/monitoramento.xlsx`.

## Como atualizar
1. Substitua `dados/monitoramento.xlsx` pela nova versão, mantendo as abas anuais `Estu_2023`, `Estu_2024`, `Estu_2025` e `Estu_2026` e os cabeçalhos do eBird.
2. Faça commit no branch `main`.
3. O GitHub Actions processa a planilha, executa as validações e publica o site no GitHub Pages.

## Critérios científicos
- Apenas listas `eBird - Stationary Count`.
- Listas `eBird - Traveling Count` excluídas.
- Processamento apenas das abas anuais; a aba agregada `2025-2026` não é somada novamente.
- `X` conta como ocorrência para riqueza e frequência, mas não para abundância numérica.
- Deduplicação por `Submission ID` + `Scientific Name`.
- Filtro de esforço: todas as listas estacionárias ou apenas duração exatamente igual a 15 minutos.
- Anos sem listas elegíveis não são apresentados como riqueza zero.

## Estrutura
- `dados/monitoramento.xlsx`: planilha fonte pública.
- `processamento/processar.py`: validação e conversão Excel → JSON.
- `site/index.html`: dashboard responsivo.
- `site/data/dados.json`: arquivo gerado automaticamente; não editar manualmente.
- `.github/workflows/atualizar-dashboard.yml`: processamento e publicação.
- `dashboard-v4_1-referencia.html`: versão offline anterior preservada como referência.

## Publicação
Em **Settings → Pages**, selecione **GitHub Actions** como fonte de publicação se ainda não estiver habilitado. O workflow utiliza `pages: write` e `id-token: write` para publicar.

Planilha e dashboard são públicos. Cada atualização do arquivo Excel fica registrada no histórico do GitHub.

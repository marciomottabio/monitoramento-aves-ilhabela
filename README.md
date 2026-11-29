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


## Taxonomia e auditoria
- Referência taxonômica versionada: `taxonomia/ebird_clements_v2026.csv` (família atribuída aos táxons presentes na base).
- Fonte oficial arquivada: `taxonomia/fontes/eBird_Taxonomy_v2026-october-2026.csv` (eBird Taxonomy v2026, Cornell Lab of Ornithology, publicada em 2 de novembro de 2026).
- O workflow utiliza a cópia local do CSV oficial, sem depender de download externo, e compara nome científico e família para cada táxon da tabela versionada.
- O script normaliza as descrições entre parênteses que acompanham os nomes das famílias no CSV e considera apenas o nome formal da família na comparação.
- Auditoria executada com sucesso em 29 de novembro de 2026: 74 táxons encontrados e nenhuma divergência de família. O relatório completo de cada execução fica disponível como artefato na respectiva execução do GitHub Actions.
- A auditoria pode ser executada manualmente em **Actions → Auditar taxonomia eBird/Clements → Run workflow**, ou automaticamente a cada mês e quando os arquivos de referência/script forem alterados. A execução mensal revalida a cópia v2026 arquivada; ela não busca automaticamente uma nova edição da taxonomia.
- O nome exportado `Columba livia (Feral Pigeon)` possui alias explícito para conferência do nome científico `Columba livia`; a grafia original da planilha é preservada na tabela.
- Para adotar uma nova edição, arquive o CSV oficial correspondente em `taxonomia/fontes/`, atualize a tabela de referência e o script/workflow para a nova versão e execute novamente a auditoria. Divergências ou táxons ausentes interrompem o workflow.
- Fonte oficial e citação: Clements et al. (2026), *The eBird/Clements checklist of Birds of the World: v2026*. https://www.birds.cornell.edu/clementschecklist/download/

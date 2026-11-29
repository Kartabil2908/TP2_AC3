# Treasure-LRU

Repositório de apoio ao trabalho acadêmico sobre políticas de cache e canais
laterais. A proposta investiga o overhead de uma política inspirada no
TreasureCache, comparando-a com LRU. Os artigos de referência e os documentos
do grupo estão separados das evidências experimentais.

## Contexto e escopo

A proposta inicial descreve uma avaliação no gem5; este repositório contém o
código-fonte de um módulo experimental para ChampSim e um overlay/runner
experimental para gem5 v24.1.0.3, mas não os simuladores, os traces ou as
suítes SPEC/PARSEC. Portanto, os resultados arquivados não são reproduzíveis
somente com este repositório.

O experimento disponível **não valida a eficácia de segurança do TreasureCache**:
os contadores `candidate_hits` indicam correspondências no buffer auxiliar, não
hits reais servidos pelo buffer nem mudanças de latência. Os testes isolados
validam operações do buffer, não uma defesa contra um atacante e uma vítima
concorrentes.

## Organização

```text
artigos/                       PDFs dos quatro trabalhos de referência
documentos/                    Proposta, trabalhos e material de apresentação
resultados/treasure-lru/        Relatório, comparação e manifesto dos resultados
  logs/                         Saídas da compilação, testes e simulações
treasure_lru/                    Módulo de substituição C++ para ChampSim
gem5/                            Overlay e runner experimental do TP2
benchmarks/                      Microbenchmark C matrix/stride
tests/                           Testes standalone do Treasure Buffer
```

- [Artigos e síntese da literatura](<./artigos/README.md>)
- [Módulo ChampSim e instruções de integração](<./treasure_lru/README.md>)
- [Overlay e execução experimental no gem5](<./gem5/README.md>)
- [Instalação automática no WSL](<./gem5/setup_gem5_wsl.sh>)
- [Template do relatório final](<./documentacao/TP2_RELATORIO_TEMPLATE.md>)
- [Relatório do que falta e plano de conclusão](<./documentacao/RELATORIO_FALTANTES_E_PLANO_TP2.md>)
- [Checklist do TP2](<./gem5/TP2_CHECKLIST.md>)
- [Microbenchmark matrix/stride](<./benchmarks/matrix_stride.c>)
- [Teste standalone do Treasure Buffer](<./tests/run_treasure_buffer_tests.ps1>)
- [Proposta do TP2](<./documentos/AC3___TP2.pdf>)
- [Trabalho prático anterior](<./documentos/Trabalho_Prático_1__Etapa_3___Final_.pdf>)
- [Artigo do TP1 em português](<./artigos/ArtigoTP1_Português.pdf>)
- [Banner do trabalho](<./documentos/Banner AC3.pdf>)
- [Resultados da PoC](<./resultados/treasure-lru/relatorio.md>)
- [Manifesto com métricas e hashes](<./resultados/treasure-lru/evidencias.json>)
- [Comparação em CSV](<./resultados/treasure-lru/comparacao.csv>)

## Resultados arquivados

| Cenário | LRU | Treasure-LRU | O que se pode concluir |
|---|---:|---:|---|
| Base (`perlbench`, 5 M instruções) | IPC 1,857 | IPC 1,857 | IPC e estatísticas LLC iguais nesta execução |
| Stress (10 mil instruções) | IPC 0,00861 | IPC 0,00861 | Os contadores do buffer foram exercitados; o desempenho não mudou |

O cenário base registrou zero inserções no buffer; no cenário de stress foram
registrados 10.173 inserções e 10.162 `candidate_hits`. Ambos usaram um único
CPU/domínio. Esses números são evidências de instrumentação, não uma medição de
proteção contra ataques nem uma estimativa geral do overhead. Os logs e métricas
são de uma compilação anterior à revisão do código agora incluído: essa versão
armazenava também evicções do mesmo domínio. Portanto, esses contadores não
representam a política corrigida abaixo e não foram reproduzidos.

## Lacunas para uma avaliação reproduzível

1. Reproduzir a compilação do módulo na revisão exata do ChampSim e arquivar as
   configurações e o script de execução.
2. Disponibilizar a origem do trace ou instruções para obtê-lo, documentando
   hashes e parâmetros de aquecimento e simulação.
3. Executar workloads representativos e cenários concorrentes com domínios de
   segurança distintos.
4. Medir hits e latências efetivamente servidos pelo buffer, comportamento da
   LLC/DRAM e overhead em relação ao baseline.
5. Revisar as alegações dos documentos anteriores: a PoC atual não demonstra
   “falsos hits” reais nem mitigação de ataques.

Os caminhos absolutos de Linux no manifesto descrevem o ambiente original de
execução e não são comandos executáveis neste repositório.

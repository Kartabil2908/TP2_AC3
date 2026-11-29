# Treasure-LRU - TP1 e TP2

Repositório acadêmico separado por trabalho prático para facilitar a leitura
dos resultados, códigos e documentação.

## Estrutura

```text
artigos/                    Artigos de referência comuns aos dois trabalhos
tp1/                        Trabalho Prático 1
  artigos/                  Artigo produzido no TP1
  documentos/               Documento final e banner
  treasure_lru/             PoC C++ para ChampSim
  resultados/               Evidências históricas da PoC
  tests/                    Testes standalone do buffer
tp2/                        Trabalho Prático 2
  documentos/               Proposta AC3___TP2.pdf
  gem5/                     Overlay, runners e ferramentas de análise
  benchmarks/               Microbenchmark matrix/stride
  tests/                    Testes do TP2
  documentacao/             Checklist e relatório final
```

## TP1

O TP1 contém a PoC histórica baseada em ChampSim e Treasure-LRU.

- [Documento do TP1](<./tp1/documentos/Trabalho_Prático_1__Etapa_3___Final_.pdf>)
- [Artigo do TP1](<./tp1/artigos/ArtigoTP1_Português.pdf>)
- [Banner do TP1](<./tp1/documentos/Banner AC3.pdf>)
- [Código ChampSim](<./tp1/treasure_lru/README.md>)
- [Resultados históricos da PoC](<./tp1/resultados/treasure-lru/relatorio.md>)
- [Testes do buffer TP1](<./tp1/tests/run_treasure_buffer_tests.ps1>)

Os contadores históricos são evidências de uma compilação anterior à revisão
que passou a rejeitar evicções do mesmo domínio. Eles não validam a eficácia
de segurança nem o custo atual da implementação.

## TP2

O TP2 contém a preparação experimental no gem5 para comparar LRU e
Treasure-LRU com O3CPU, caches privadas L1, LLC L2 compartilhada e modo SE.

- [Proposta do TP2](<./tp2/documentos/AC3___TP2.pdf>)
- [Instruções e estado do gem5](<./tp2/gem5/README.md>)
- [Overlay do gem5](<./tp2/gem5/apply_gem5_overlay.py>)
- [Runner matrix/stride](<./tp2/gem5/run_tp2_matrix.py>)
- [Runner SPEC/PARSEC](<./tp2/gem5/run_tp2_workloads.py>)
- [Agregador de resultados](<./tp2/gem5/analyze_tp2_runs.py>)
- [Microbenchmark C](<./tp2/benchmarks/matrix_stride.c>)
- [Checklist do TP2](<./tp2/documentacao/TP2_CHECKLIST.md>)
- [Template do relatório](<./tp2/documentacao/TP2_RELATORIO_TEMPLATE.md>)
- [Estado atual e plano de conclusão](<./tp2/documentacao/RELATORIO_FALTANTES_E_PLANO_TP2.md>)

## Artigos comuns

- [Síntese da literatura](<./artigos/README.md>)
- [TreasureCache](<./artigos/TreasureCache_Hiding_Cache_Evictions_Against_Side_Channel_Attacks.pdf>)
- [Dynamic Soft Isolation](<./artigos/Dynamic soft isolation and restricted eviction for cache side channel.pdf>)
- [Ataques LLC em nuvem pública](<./artigos/Last-Level Cache Side-Channel Attacks Are Feasible.pdf>)
- [GhostCache](<./artigos/GhostCache_ Timer-_and Counter_Free Cache Attacks Exploiting.pdf>)

## Limitação global

O repositório possui infraestrutura reproduzível e testes locais. A execução
real no gem5, SPEC/PARSEC e os resultados finais ainda dependem de Linux/WSL,
workloads licenciados e compilação do gem5.

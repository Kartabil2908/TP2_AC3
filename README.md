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
  tests/                    Testes isolados do buffer
tp2/                        Trabalho Prático 2
  documentos/               Proposta AC3___TP2.pdf e banner do TP2
  gem5/                     Integração ClassicCache, scripts de execução e análise
  treasurecache_ruby/       Implementação funcional TreasureCache em Ruby (MESI_Two_Level)
  benchmarks/               Testes de matriz e colisão física
  tests/                    Testes do TP2
  documentacao/             Lista de verificação, relatórios e resultados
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
- [Banner do TP2](<./tp2/documentos/Banner TP2.pdf>)
- [Instruções e estado do gem5](<./tp2/gem5/README.md>)
- [Alterações de integração do gem5](<./tp2/gem5/apply_gem5_overlay.py>)
- [Reprodução dos microbenchmarks](<./tp2/gem5/reproduce_microbenchmarks.sh>)
- [Reprodução PARSEC](<./tp2/parsec/README.md>)
- [Microbenchmark C](<./tp2/benchmarks/matrix_stride.c>)
- [Lista de verificação do TP2](<./tp2/documentacao/TP2_CHECKLIST.md>)
- [Relatório consolidado do TP2](<./tp2/documentacao/RELATORIO_CONSOLIDADO_TP2.md>)
- [Demonstração funcional em Ruby](<./tp2/treasurecache_ruby/README.md>)
- [Relatório da demonstração Ruby](<./tp2/documentacao/resultados_treasurecache_ruby/relatorio_treasurecache_ruby.md>)
- [Comparativo TP1–TP2](<./tp2/documentacao/RELATORIO_COMPARATIVO_TP1_TP2.md>)
- [Especificação da demonstração funcional](<./tp2/documentacao/ESPECIFICACAO_DEMONSTRACAO_FUNCIONAL_TREASURECACHE.md>)

## Artigos comuns

- [Síntese da literatura](<./artigos/README.md>)
- [TreasureCache](<./artigos/TreasureCache_Hiding_Cache_Evictions_Against_Side_Channel_Attacks.pdf>)
- [Dynamic Soft Isolation](<./artigos/Dynamic soft isolation and restricted eviction for cache side channel.pdf>)
- [Ataques LLC em nuvem pública](<./artigos/Last-Level Cache Side-Channel Attacks Are Feasible.pdf>)
- [GhostCache](<./artigos/GhostCache_ Timer-_and Counter_Free Cache Attacks Exploiting.pdf>)

## Limitação global

O recorte de microbenchmarks foi executado no gem5 v24.1.0.3 em 29/11/2026:
24 simulações, quatro cenários, três repetições pareadas e 31 testes locais
aprovados. Consulte o [relatório experimental](<./tp2/documentacao/resultados_microbenchmarks/relatorio_microbenchmarks.md>).

PARSEC também foi executado: 12 medições aceitas, x264 sem perdas com dois
quadros de simsmall e freqmine simsmall completo, com três repetições por
política. As saídas foram validadas e os seis pares auditados. Consulte o
[relatório PARSEC](<./tp2/documentacao/resultados_parsec/relatorio_parsec.md>)
e a [reprodução](<./tp2/parsec/README.md>). Os dois recortes somam 36 simulações
aceitas; o projeto tem 43 testes Python aprovados.

O recorte exploratório (`ClassicCache`, 36 simulações) não inclui SPEC CPU 2017,
embora a proposta original previsse essa suíte, e apenas instrumenta
identificadores de blocos sem servir dados. Já a prova de conceito funcional em
Ruby (`MESI_Two_Level`) armazena e devolve linhas completas de 64 bytes com
latência configurável, validando correção, temporização, mitigação no limiar
DRAM (`100% -> 50%`) e custo em `O3CPU` sobre cargas sintéticas locais. Os
resultados permanecem limitados às cargas, janelas e parâmetros avaliados.

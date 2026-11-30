# Demonstração funcional do TreasureCache em gem5 Ruby (`MESI_Two_Level`)

## 1. Objetivo e escopo

Este relatório documenta a implementação funcional e a validação experimental do buffer de ocultação de evicções **TreasureCache** no simulador **gem5 v24.1.0.3** (`v24.1.0.3-0-gb9da2bf`), seguindo a [especificação de handoff](../ESPECIFICACAO_DEMONSTRACAO_FUNCIONAL_TREASURECACHE.md) e o modelo de Li et al. (*TreasureCache: Hiding Cache Evictions Against Side-Channel Attacks*, IEEE TDSC, 2024).

Os 36 resultados exploratórios anteriores do TP2 (24 microbenchmarks e 12 execuções PARSEC sobre `ClassicCache`) e os logs históricos do TP1 permanecem preservados e inalterados em seus respectivos diretórios. Este documento apresenta exclusivamente a nova prova de conceito funcional em Ruby, separando os quatro eixos exigidos: correção dos dados, temporização, mitigação e custo.

## 2. Arquitetura e implementação

### 2.1 Justificativa do protocolo `MESI_Two_Level`

Em vez da política `ClassicCache`, onde o controlador de substituição não fornece dados nem gerencia respostas de coerência, a extensão funcional foi integrada ao subsistema **Ruby** com o protocolo **`MESI_Two_Level`**. Nesse protocolo, cada núcleo possui caches privadas `L1I` e `L1D` e compartilha uma cache `L2` inclusiva que atua como LLC (`MESI_Two_Level-L2cache.sm`). Essa organização corresponde diretamente ao controlador de cache compartilhada indicado na especificação (`MESI_Two_Level-L2cache.sm`) e permite interceptar evicções limpas e sujas, modificar a invalidação reversa (`back-invalidation`) e responder a faltas da LLC diretamente a partir do buffer.

### 2.2 Componentes implementados

Os arquivos da extensão estão organizados no overlay [tp2/treasurecache_ruby](../../treasurecache_ruby):

- [`TreasureBuffer.hh`](../../treasurecache_ruby/src/mem/ruby/structures/TreasureBuffer.hh), [`TreasureBuffer.cc`](../../treasurecache_ruby/src/mem/ruby/structures/TreasureBuffer.cc) e [`RubyTreasureBuffer.py`](../../treasurecache_ruby/src/mem/ruby/structures/RubyTreasureBuffer.py): implementam o `SimObject` `RubyTreasureBuffer`, acoplado ao `L2Cache_Controller` (`MESI_Two_Level-L2cache.sm`). O buffer é totalmente associativo (`256` entradas = `8 KiB` por núcleo para `2` núcleos com linhas de `64` bytes), armazena o `DataBlock` completo de `64` bytes, o vetor de propriedade `security_domain_list`, contadores por domínio e `global_threshold = 128`, com semente fixa (`seed = 42`).
- [`MESI_Two_Level-msg.sm`](../../treasurecache_ruby/src/mem/ruby/protocol/MESI_Two_Level-msg.sm) e [`MESI_Two_Level-L1cache.sm`](../../treasurecache_ruby/src/mem/ruby/protocol/MESI_Two_Level-L1cache.sm): adicionam os tipos `ACK_EXIST` e `ACK_NOTEXIST` às respostas de invalidação direcionadas ao controlador L2. Quando a L2 envia `INV` para uma evicção, a L1 responde `ACK_EXIST` se ainda mantinha a linha (`S`, `E`, `SM`, `PF_SM`), `DATA` se modificada (`M`, `M_I`), ou `ACK_NOTEXIST` se a cópia já havia sido removida silenciosamente (`NP`, `I`, etc.).
- [`MESI_Two_Level-L2cache.sm`](../../treasurecache_ruby/src/mem/ruby/protocol/MESI_Two_Level-L2cache.sm):
  - **Inserção segura:** somente evicções com cópias confirmadas em caches privadas (`ACK_EXIST` ou writeback `WB_Data`/`WB_Data_clean`) ou causadas por recarga de um bloco vindo do próprio buffer (`reload_triggered`) entram no buffer.
  - **Substituição segura:** se o domínio atingir `global_threshold`, executa `ownership_invalidation` antes de reivindicar o novo bloco; quando não há vaga livre, `secure_eviction` substitui apenas entradas sem nenhum domínio proprietário.
  - **Consistência de linhas sujas:** evicções sujas gravam simultaneamente na memória (via `Directory`) e no buffer (sobrescrevendo cópias existentes ou atualizando cópias já presentes mesmo em evicções filtradas, sem descartar dados modificados). `functionalWrite` mantém o buffer coerente com escritas funcionais.
  - **Atendimento de faltas e contadores:** na falta da LLC (`NP`), `probeDemand` consulta o buffer e contabiliza separadamente `tagMatches`, `bufferDataHits`, `bufferDataReturns` e `memoryAccesses`, além de histogramas de latência (`llcHitLatency`, `bufferHitLatency`, `memoryLatency`).
- [`MESI_Two_Level-dir.sm`](../../treasurecache_ruby/src/mem/ruby/protocol/MESI_Two_Level-dir.sm): trata `CleanReplacement` e `Data` no estado `I` quando uma linha recarregada diretamente do buffer é posteriormente evictada da L2.

### 2.3 Verificação de equivalência da linha de base

Com `enabled = False`, todas as consultas ao buffer retornam ausência, evicções são ignoradas e nenhuma latência adicional é somada. Em execução pareada de `timing_bench_gem5`, o binário sem modificações (`gem5.base.opt`, SHA-256 `fd8aef01...`) e o binário modificado com `--treasure-enabled=0` (`c2126d01...`) produziram contagens bit a bit idênticas: `46/2221` (`L1D0`), `108/26147` (`L1I0`), `1005/2640` (`L1D1`), `173/9615` (`L1I1`) e `385/1332` (`L2`), além de `llc_cycles = 15`, `buf_cycles = 33` e `mem_cycles = 33`.

## 3. Resultados experimentais

Todos os experimentos usaram sistema `X86` em modo SE com `2` núcleos a `2 GHz`, `L1I = 32 KiB` (8 vias), `L1D = 64 KiB` (8 vias), `L2 = 2 MiB` (16 vias, linhas de `64` bytes) e `8 GiB` de memória, via [se_ruby_treasure.py](../../treasurecache_ruby/configs/se_ruby_treasure.py) e [run_experiments.py](../../treasurecache_ruby/run_experiments.py). Os dados consolidados estão em [summary.json](./summary.json) e os hashes em [environment.json](./environment.json).

### A. Correção dos dados (`roundtrip_test`)

O teste [`roundtrip_test.c`](../../treasurecache_ruby/benchmarks/roundtrip_test.c) em `TimingSimpleCPU` inicializa uma linha de `64` bytes com padrão conhecido (`v1`), força sua evicção pelo núcleo 1 via conjunto conflitante na LLC, relê a linha para verificar todos os `8` inteiros de `64` bits, sobrescreve a linha com `v2`, força nova evicção suja e torna a verificar `v2`, além de ler uma linha fria.

| Configuração | `errs` | `demandLookups` | `tagMatches` | `bufferDataHits` | `bufferDataReturns` | `memoryAccesses` | `dirtyOverwrites` |
|---|---:|---:|---:|---:|---:|---:|---:|
| `baseline_lru` (`enabled=0`) | 0 | 0 | 0 | 0 | 0 | 378 | 0 |
| `treasure_enabled` (`enabled=1`) | 0 | 378 | 34 | 34 | 34 | 344 | 2 |

Todos os bytes retornados conferiram com a referência (`errs = 0`), incluindo `2` sobrescritas sujas (`dirtyOverwrites = 2`) e distinção explícita entre `tagMatches` (34), `bufferDataHits` (34), `bufferDataReturns` (34) e `memoryAccesses` (344).

### B. Temporização (`timing_bench`)

O benchmark [`timing_bench.c`](../../treasurecache_ruby/benchmarks/timing_bench.c) em `TimingSimpleCPU` isola em três conjuntos distintos da L2: (i) uma linha residente na L2 (`llc_line`), (ii) uma linha evictada da L2 enquanto presente na L1D (`buf_line`) e (iii) uma linha removida antes da L1D e depois evictada da L2 com `ACK_NOTEXIST` (`mem_line`).

| Configuração | `llc_cycles` (CPU) | `buf_cycles` (CPU) | `mem_cycles` (CPU) | Média L2 LLC-hit | Média L2 Buffer-hit | Média L2 Memória |
|---|---:|---:|---:|---:|---:|---:|
| `baseline_lru` (`enabled=0`) | 15 | 33 | 33 | 2,00 ciclos | — | 109,44 ciclos |
| `treasure_lat2` (`hit_latency=2`) | 15 | 16 | 33 | 2,00 ciclos | 4,00 ciclos | 109,99 ciclos |
| `treasure_lat0` (`hit_latency=0`) | 15 | 15 | 33 | 2,00 ciclos | 2,00 ciclos | 109,99 ciclos |

Na configuração padrão (`hit_latency = 2`), o caminho do buffer entrega a linha em `4,00` ciclos no controlador L2 (`16` ciclos medidos via `rdtsc` na CPU), eliminando o salto para `33` ciclos da memória principal (`109,99` ciclos no controlador L2).

![Temporização dos três caminhos](./figures/temporizacao_caminhos.png)

### C. Demonstração de mitigação (`mitigation_bench`)

O benchmark [`mitigation_bench.c`](../../treasurecache_ruby/benchmarks/mitigation_bench.c) executa `20` rodadas pareadas em `TimingSimpleCPU` com dois domínios explícitos (`cpu0` monitorado, `cpu1` observador/pressão) sob três regimes: `no_conflict` (controle sem conflito na LLC), `cross_conflict` (pressão de `cpu1` no mesmo conjunto da L2) e `same_domain` (evicção pelo próprio `cpu0`). A métrica pré-definida é a acurácia de um classificador por limiar distinguindo `cross_conflict` de `no_conflict`.

| Configuração | `no_conflict` (média ± dp) | `cross_conflict` (média ± dp) | `same_domain` (média ± dp) | Acurácia limiar DRAM (28 ciclos) | Acurácia limiar oráculo 1 ciclo (20 ciclos) |
|---|---:|---:|---:|---:|---:|
| `baseline_lru` (`enabled=0`) | 19,40 ± 0,82 | 37,00 ± 0,00 | 36,95 ± 4,41 | **100,0%** | 100,0% |
| `treasure_lat2` (`hit_latency=2`) | 19,60 ± 0,94 | 20,00 ± 0,00 | 21,00 ± 4,27 | **50,0%** | 85,0% |
| `treasure_lat0` (`hit_latency=0`) | 19,10 ± 0,45 | 19,85 ± 0,37 | 19,90 ± 4,02 | **50,0%** | 90,0% |

Na linha de base LRU, a evicção cruzada eleva a latência de `19,4` para `37,0` ciclos, permitindo classificação perfeita (`100%`). Com `TreasureCache`, todas as `20` rodadas de conflito cruzado são servidas pelo buffer em `20` ciclos (`19`–`20` ciclos em `lat0`), derrubando a acurácia do observador no limiar DRAM para **50,0%** (equivalente ao acaso). Em contrapartida, registra-se com transparência que, em um simulador determinístico sem ruído, um observador ideal com resolução de `1` ciclo (`limiar = 20`) ainda distingue `19` de `20` ciclos com `85%`–`90%` de acurácia devido ao ciclo adicional de alocação na recarga da L2.

![Mitigação e classificação do observador](./figures/mitigacao_classificacao.png)

### D. Custo de desempenho (`O3CPU`)

As medições de custo foram executadas em `X86O3CPU` com janela fixa (`warmup = 50.000` instruções, `ROI = 200.000` instruções no núcleo 0) nas cargas sintéticas `controlled_collision` e `matrix_strided` (`256 x 2048`, saltos `16/1`).

| Carga | Política | IPC médio | Ticks da ROI | Acessos L2 | Falhas L2 | Hits no buffer | Acessos à memória | `evictionsFiltered` / `Observed` | `ownershipInvalidations` / `secureEvictions` |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `controlled_collision` | `baseline_lru` | 0,110683 | 1.804.618.000 | 207.288 | 194.960 | 0 | 194.960 | — | — |
| `controlled_collision` | `treasure_enabled` | 0,155989 (+40,9%) | 1.283.547.000 (-28,9%) | 459.189 | 454.870 | 454.870 | 0 | 0 / 454.871 | 0 / 0 |
| `matrix_strided` | `baseline_lru` | 0,481281 | 404.913.000 | 55.160 | 55.160 | 0 | 55.160 | — | — |
| `matrix_strided` | `treasure_enabled` | 0,513448 (+6,7%) | 374.848.000 (-7,4%) | 55.015 | 55.015 | 32 | 54.983 | 54.971 / 55.015 | 25 / 21 |

Em `controlled_collision`, as 32 linhas em disputa cabem no buffer de 256 entradas, eliminando os acessos à memória na ROI e elevando o IPC em `40,9%`. Em `matrix_strided`, a política de inserção segura filtrou `99,92%` das evicções (`54.971` de `55.015`) e exerceu `25` invalidações de propriedade e `21` evicções seguras sem descartar nenhuma inserção elegível (`insertionsDropped = 0`), reduzindo o tempo da ROI em `7,4%`.

![Custo de desempenho em O3CPU](./figures/custo_o3cpu.png)

![Tráfego à DRAM e eventos de propriedade do buffer](./figures/dram_e_eventos_buffer.png)

## 4. Limitações

- Os resultados valem exclusivamente para o protocolo `MESI_Two_Level`, os parâmetros configurados (`256` entradas, `global_threshold = 128`, `2` núcleos) e as cargas sintéticas locais executadas em modo SE.
- O mecanismo `clflush` constante (Seção V-F do artigo) não foi implementado nesta prova de conceito em modo SE, pois o escopo avaliou evicções por conflito de conjuntos e coerência.
- O ganho de IPC observado nas cargas sintéticas de alta contenção não implica ganho equivalente nem custo nulo em aplicações gerais ou em outros protocolos.

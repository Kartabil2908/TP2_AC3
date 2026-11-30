# Relatório consolidado do TP2: instrumentação ClassicCache e demonstração funcional Ruby

## 1. Ambiente

- **gem5:** `v24.1.0.3` (revisão `b9da2bfe1e21f6efa2730edd4e80e58c5d965458`)
- **Tag do repositório gem5:** `v24.1.0.3-0-gb9da2bf`
- **CPU:** `X86O3CPU` a `2 GHz` (e `X86TimingSimpleCPU` a `2 GHz` nos testes isolados de correção, temporização e mitigação em Ruby)
- **SO Linux/WSL:** `Linux-6.6.87.2-microsoft-standard-WSL2-x86_64-with-glibc2.39` (Ubuntu 24.04 no WSL2, GCC 13.3.0)
- **Cache L1 I:** `32 KiB`, `8` vias
- **Cache L1 D:** `64 KiB`, `8` vias
- **Cache L2/LLC:** `2 MiB`, `16` vias, compartilhada
- **Linha de cache:** `64` bytes
- **Memória:** `8 GiB` (`DDR3_1600_8x8` no recorte `ClassicCache`; memória Ruby no protocolo `MESI_Two_Level`)
- **Modo:** Syscall Emulation (`SE`)

## 2. Metodologia

O TP2 foi executado em duas frentes complementares sobre o mesmo simulador (`gem5 v24.1.0.3`):

1. **Recorte exploratório (`ClassicCache`):** execução pareada entre `LRU` e a instrumentação `Treasure-LRU` (36 simulações: 24 de microbenchmarks em 2 núcleos e 12 de PARSEC em 4 núcleos, com aquecimento e janela ROI fixa de 300 mil instruções no núcleo 0). `SPEC CPU 2017`, prevista na proposta original, foi excluída do escopo por restrição de licenciamento/disponibilidade e registrada como limitação.
2. **Demonstração funcional (`Ruby MESI_Two_Level`):** integração do `RubyTreasureBuffer` (`256` entradas, `global_threshold = 128`, latência adicional padrão de `2` ciclos) ao controlador compartilhado `L2Cache_Controller` e protocolo `ACK_EXIST`/`ACK_NOTEXIST` na L1, validada separadamente nos critérios A (correção dos dados), B (temporização), C (mitigação) e D (custo em `O3CPU`).

## 3. Cargas de trabalho

| Suíte / Etapa | Benchmark / Perfil | Entrada e variante | Núcleos | Repetições / Rodadas |
|---|---|---|---:|---:|
| Microbenchmark (`ClassicCache`) | `llc_resident`, `sequential`, `strided`, `controlled_collision` | Matrizes `64x1024` / `256x2048` e colisão física | 2 | 3 por política |
| PARSEC 3.0 (`ClassicCache`) | `x264` | `simsmall`, dois quadros, sem perdas (QP=0) | 4 | 3 por política |
| PARSEC 3.0 (`ClassicCache`) | `freqmine` | `simsmall`, completa, limiar 220 | 4 | 3 por política |
| Ruby Funcional (A, B, C) | `roundtrip_test`, `timing_bench`, `mitigation_bench` | Cargas sintéticas em `TimingSimpleCPU` | 2 | 1 a 20 rodadas pareadas |
| Ruby Custo (D) | `controlled_collision`, `matrix_strided` | ROI `200.000` insts em `O3CPU` (`warmup = 50.000`) | 2 | 1 par por carga |

## 4. Resultados

### 4.1 Recorte exploratório (`ClassicCache`: 36 execuções)

Os arquivos detalhados estão em [`resultados_microbenchmarks/analysis_complete/results.md`](./resultados_microbenchmarks/analysis_complete/results.md) e [`resultados_parsec/relatorio_parsec.md`](./resultados_parsec/relatorio_parsec.md). Em todas as 36 execuções pareadas, `LRU` e `Treasure-LRU` apresentaram valores idênticos de IPC, taxa de falhas da LLC e tempo da ROI:

| Carga | IPC comum (`LRU` = `Treasure-LRU`) | Falhas LLC | Tempo da ROI |
|---|---:|---:|---:|
| `llc_resident` | 1,605268 | 0,000% | 59,9825 µs |
| `sequential` | 0,318881 | 100,000% | 376,6035 µs |
| `strided` | 0,337426 | 100,000% | 605,8985 µs |
| `controlled_collision` | 1,101314 | 59,694% | 136,3430 µs |
| `freqmine` (`simsmall`) | 0,561996 | 99,954217% | 534,3895 µs |
| `x264` (reduzido, sem perdas) | 3,289900 | 11,519845% | 84,2410 µs |

### 4.2 Demonstração funcional (`Ruby MESI_Two_Level`)

Os dados completos, hashes e figuras estão em [`resultados_treasurecache_ruby/relatorio_treasurecache_ruby.md`](./resultados_treasurecache_ruby/relatorio_treasurecache_ruby.md), [`summary.json`](./resultados_treasurecache_ruby/summary.json) e [`environment.json`](./resultados_treasurecache_ruby/environment.json):

- **A — Correção (`roundtrip_test`):** `errs = 0` após evicção limpa e sobrescrita suja (`dirtyOverwrites = 2`), com `34` `tagMatches`, `34` `bufferDataHits`, `34` `bufferDataReturns` e `344` `memoryAccesses`.
- **B — Temporização (`timing_bench`):** `llc_cycles = 15`, `buf_cycles = 16` (`4,00` ciclos no controlador L2 com `hit_latency = 2`; `15` ciclos com `hit_latency = 0`) e `mem_cycles = 33` (`109,99` ciclos na L2), contra `buf_cycles = 33` na linha de base LRU.
- **C — Mitigação (`mitigation_bench`):** no limiar DRAM (`28` ciclos), a acurácia do observador cai de **100,0%** (`19,4` vs `37,0` ciclos na base) para **50,0%** com `TreasureCache` (`19,6` vs `20,0` ciclos em `lat2`). No limiar oráculo de `1` ciclo (`20` ciclos), a separação residual determinística de `1` ciclo mantém `85%`–`90%` de acurácia.
- **D — Custo (`O3CPU`):** em `controlled_collision`, `IPC` médio sobe de `0,110683` para `0,155989` (`+40,9%`) e tempo cai `28,9%` (`454.870` hits no buffer, `0` acessos à memória na ROI); em `matrix_strided`, `IPC` médio sobe de `0,481281` para `0,513448` (`+6,7%`), tempo cai `7,4%`, com `99,92%` das evicções filtradas (`54.971 / 55.015`), `25` `ownershipInvalidations`, `21` `secureEvictions` e `0` `insertionsDropped`.

## 5. Análise

- No recorte `ClassicCache`, a igualdade entre `LRU` e `Treasure-LRU` decorre do fato de a política de substituição apenas instrumentar metadados e contadores (`candidateHits`), sem armazenar conteúdo nem atender faltas da LLC.
- Na extensão funcional em Ruby (`MESI_Two_Level`), o buffer passa a armazenar e devolver o bloco completo de `64` bytes com latência controlada próxima à da LLC, fechando a lacuna temporal entre LLC e DRAM (`19–20` vs `37` ciclos) e preservando coerência inclusive em evicções sujas.
- Sob alta contenção de conjunto (`controlled_collision`), o buffer absorve os re-acessos das linhas protegidas e reduz acessos à DRAM; sob varredura ampla (`matrix_strided`), a política de inserção segura filtra quase todas as evicções não exploráveis.

## 6. Conclusão

O trabalho separa claramente o que foi obtido em cada etapa: o recorte `ClassicCache` valida a metodologia pareada em 36 execuções sem demonstrar mitigação, enquanto a prova de conceito em Ruby `MESI_Two_Level` comprova recuperação íntegra dos dados, latência configurada do buffer, redução da acurácia do observador no limiar DRAM de `100%` para `50%` e o custo/benefício medido em `O3CPU`. As limitações incluem a exclusão do `SPEC CPU 2017`, o uso de cargas sintéticas no recorte Ruby, a ausência do `clflush` em tempo constante em modo SE e a separabilidade residual de `1` ciclo sob observação ideal sem ruído.

# Avaliação experimental da instrumentação Treasure-LRU no gem5

## Escopo e resultado

Foram concluídas 24 simulações reais de microbenchmarks em 2026-11-29, organizadas em pares LRU/Treasure-LRU. A avaliação mede a integração de um buffer de identificadores de blocos e seus contadores. O protótipo não serve dados pelo buffer e não implementa uma defesa funcional contra ataques.

SPEC CPU 2017 e PARSEC 3.0 não foram executados: os programas e as entradas não estavam disponíveis. Os microbenchmarks não substituem essas suítes na proposta original sem uma revisão explícita de escopo.

## Ambiente e metodologia

- gem5: tag v24.1.0.3, commit `b9da2bfe1e21f6efa2730edd4e80e58c5d965458`.
- Ambiente de execução: `Linux-6.6.87.2-microsoft-standard-WSL2-x86_64-with-glibc2.39`.
- Compilador C: `gcc (Ubuntu 13.3.0-6ubuntu2~24.04.1) 13.3.0`.
- Dois núcleos X86O3CPU, 2 GHz, modo de emulação de chamadas de sistema (SE), dois processos independentes com uma thread cada.
- Por núcleo: L1I de 32 KiB e L1D de 64 KiB, ambas de 8 vias e com LRU.
- LLC: L2 compartilhada de 2 MiB e 16 vias, linhas de 64 bytes, sem prefetcher.
- Memória: 8GiB DDR3_1600_8x8.
- Apenas a política da LLC muda dentro de cada par.
- Aquecimento: pelo menos 100.000 instruções por núcleo, com O3CPU, após ambos os processos sinalizarem o fim da inicialização da matriz.
- ROI: meta de 300.000 instruções no núcleo 0; o núcleo 1 executa concorrentemente. As contagens reais e os ticks inicial/final estão nos arquivos roi.json.
- Estatísticas zeradas apenas no início da ROI; entradas da cache e do buffer são preservadas.
- Contagens efetivas do núcleo 0: 300.000 a 300.003. O gem5 pode ultrapassar a meta no último lote de aposentadoria.
- Contagens efetivas do núcleo 1, concorrente: 85.150 a 517.784; não foi imposta uma ROI independente a esse núcleo.
- IPC obtido dos contadores dos núcleos, sem misturar os IPCs por thread; a tabela usa a média dos dois núcleos.
- Taxa de falhas: overallMisses / overallAccesses da LLC. Tempo: simTicks / simFreq da ROI.
- Variação percentual: (Treasure - LRU) / LRU x 100. Denominador zero é registrado como N/A.

## Cargas de trabalho

| Perfil | Matriz por processo | Salto de acesso CPU0/CPU1 | Alocação por processo |
|---|---|---|---|
| Residente na LLC | 64 x 1024 | 1 / 16 | 512 KiB |
| Sequencial | 256 x 2048 | 1 / 16 | 4 MiB |
| Com saltos | 256 x 2048 | 16 / 1 | 4 MiB |

O diagnóstico adicional controlled_collision acessa 16 linhas por núcleo, separadas por 128 KiB em regiões físicas diferentes de 2 MiB por processo. Process.map fixa os mapeamentos em 0x10000000 e 0x10200000, com endereço virtual 0x40000000. O deslocamento inicial é 0x1F800. As 32 linhas físicas distintas coincidem no conjunto 2016 da mesma LLC de 16 vias; não houve redução da cache para obter o conflito. Os endereços estão em roi.json. Esse arranjo artificial valida a instrumentação e não representa um programa natural.

A matriz usa elementos uint64_t. Os perfis mudam dimensões e ordem de acesso; não são substitutos medidos de mcf, gcc, perlbench, x264 ou freqmine.

## Desempenho medido

| Perfil | Repetições por política | IPC LRU | IPC do protótipo | Taxa LLC LRU (%) | Taxa LLC do protótipo (%) | Tempo LRU (µs) | Tempo PoC (µs) | Delta IPC (%) | Delta tempo (%) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| llc_resident | 3 | 1.605268 | 1.605268 | 0.000 | 0.000 | 59.982 | 59.982 | 0.000 | 0.000 |
| sequential | 3 | 0.318881 | 0.318881 | 100.000 | 100.000 | 376.603 | 376.603 | 0.000 | 0.000 |
| strided | 3 | 0.337426 | 0.337426 | 100.000 | 100.000 | 605.899 | 605.899 | 0.000 | 0.000 |
| controlled_collision | 3 | 1.101314 | 1.101314 | 59.694 | 59.694 | 136.343 | 136.343 | 0.000 | 0.000 |

As médias e os desvios-padrão amostrais completos estão em analysis_complete/summary.json. As repetições usam entradas e parametros fixos; repetibilidade em um simulador determinístico não demonstra representatividade para outras entradas ou programas.

![Comparação de IPC, taxa de falhas e tempo](figures/comparacao_microbenchmarks.png)

As barras representam médias; as barras de erro representam desvios-padrão amostrais, podendo ser invisiveis quando as repetições são idênticas.

## Instrumentação do buffer na ROI

| Perfil | Repetição | Evicções entre núcleos | Mesmo núcleo | Inserções | Sobrescritas FIFO | Candidatos | Outro núcleo | Evicções sem domínio | Consultas sem domínio reconhecido |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| llc_resident | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| llc_resident | 2 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| llc_resident | 3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| sequential | 1 | 0 | 53765 | 0 | 0 | 1 | 0 | 0 | 0 |
| sequential | 2 | 0 | 53765 | 0 | 0 | 1 | 0 | 0 | 0 |
| sequential | 3 | 0 | 53765 | 0 | 0 | 1 | 0 | 0 | 0 |
| strided | 1 | 3 | 90006 | 3 | 3 | 0 | 0 | 0 | 0 |
| strided | 2 | 3 | 90006 | 3 | 3 | 0 | 0 | 0 | 0 |
| strided | 3 | 3 | 90006 | 3 | 3 | 0 | 0 | 0 | 0 |
| controlled_collision | 1 | 10395 | 11755 | 10395 | 1 | 10395 | 0 | 24406 | 0 |
| controlled_collision | 2 | 10395 | 11755 | 10395 | 1 | 10395 | 0 | 24406 | 0 |
| controlled_collision | 3 | 10395 | 11755 | 10395 | 1 | 10395 | 0 | 24406 | 0 |

Os contadores desta etapa são restritos à ROI após a reinicialização dos contadores do gem5. Candidatos são correspondências de identificadores de blocos, não acertos atendidos nem dados retornados. Os RequestorIDs internos são mapeados pelos prefixos explícitos cpu0 e cpu1, pois o gem5 remove o nome System do registro de requisitantes. I-cache, D-cache e MMU do mesmo núcleo pertencem ao mesmo domínio. Tráfego sem prefixo reconhecido é contado separadamente e não é classificado como evicção cruzada. Essa convenção representa domínios por núcleo, não uma prova de isolamento entre processos.

A reinicialização dos contadores zera os contadores, mas preserva as entradas do buffer. Por isso uma correspondência na ROI pode se referir a uma inserção feita durante o aquecimento, mesmo quando o contador de inserções da ROI é zero.

Evicções sem domínio incluem casos em que o proprietário ou o requisitante não pode ser associado a um núcleo. Elas são excluídas das evicções cruzadas, não preenchidas por inferência. O diagnóstico exige zero consultas de demanda sem domínio conhecido e valores positivos de evicções cruzadas, inserções, sobrescritas e correspondências de identificadores de blocos. Uma sobrescrita válida demonstra pressão sobre o FIFO, não ocupação permanentemente máxima.

## Validação e limites

Os testes automatizados verificam o checksum e os argumentos do microbenchmark, a capacidade e o FIFO do buffer, a leitura de estatísticas, a seleção de CPUs ativas, o tratamento de zeros e a preservação das repetições. As simulações exigem a conclusão explícita da ROI e mantêm os arquivos stats.txt originais.

Esta implementação preserva o LRU efetivo e não modela latência, fornecimento de dados ou coerência de um buffer de proteção. Portanto, diferenças pequenas ou nulas nas métricas simuladas não estimam o custo adicional de desempenho de uma implementação funcional TreasureCache. O tempo de compilação e o tempo decorrido no computador hospedeiro do simulador não são tempo simulado do programa.

## Conclusão e pendências

O recorte de microbenchmarks fornece medições reais e reproduzíveis para a instrumentação da LLC no gem5. Ele não permite confirmar a hipótese original sobre o custo de uma defesa funcional sob SPEC/PARSEC, nem concluir que ataques foram bloqueados.

Para cumprir integralmente a proposta original, ainda é necessário obter SPEC/PARSEC com suas entradas, validar os modos de execução e threads dessas aplicações, implementar a semântica funcional e a latência do buffer ou obter aprovação de um recorte de instrumentação, e executar a avaliação correspondente.

## Reprodução e evidências

- `bash tp2/gem5/reproduce_microbenchmarks.sh`: compilação do microbenchmark, testes e pares experimentais.
- `runs.json`: pares das matrizes; `controlled_collision/runs.json`: diagnóstico; `runs_complete.json`: consolidação.
- `environment.json` e `environment_complete.json`: versões e hashes dos respectivos cópias preservadas de fontes.
- `environment_complete.gem5.patch`: diferenças rastreadas aplicadas ao gem5; os novos arquivos do overlay estão no projeto.
- `audit.json`: verificação de arquitetura, pares, tempos e contagens reais de instruções.
- `analysis_complete/results.csv`, `results.md`, `summary.json`: resultados consolidados; `analysis/` preserva as matrizes.
- `*/rep*/{lru,treasure_lru}/stats.txt`, `roi.json`, `run.log`, `config.ini`, `config.json`: evidências brutas.
- Os testes curtos em gem5 v25.1 usados para conferir a configuração não integram esta tabela.

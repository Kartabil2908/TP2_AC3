# PARSEC no gem5: x264 e freqmine

## Escopo

Foram executadas 12 simulações O3 reais: dois programas PARSEC, três repetições por programa e duas políticas. São amostras curtas da entrada simsmall, separadas dos 24 testes anteriores de microbenchmarks. SPEC não foi usado nesta etapa.

O protótipo Treasure-LRU registra identificadores de blocos e contadores, preservando o LRU efetivo. Não serve dados, não modela latência de proteção e não demonstra eficácia contra ataques.

O x264 usa modo sem perdas (QP=0), limitado aos dois primeiros quadros 640×360 da entrada simsmall. O freqmine usa a entrada simsmall completa, kosarak_250k.dat, limiar 220. A variante x264 é explícita e não representa a configuração-padrão com perdas da suíte.

## Obtenção e validação

Código: [darchr/parsec-benchmark](https://github.com/darchr/parsec-benchmark.git), commit `153367d3056567e0f1ea56d72f80dda7337a0dad`, versão `3.0-beta-20150206`. Entradas: [arquivo de simulação](https://github.com/cirosantilli/parsec-benchmark/releases/download/3.0/parsec-3.0-input-sim.tar.gz), SHA-256 `378b3653d8597cad29476b20ff520bdb25b8e90269a3f044e262ff660899fed2`.

Foram compiladas versões estáticas nativas e gem5 com GCC/G++ 13.3 no Ubuntu 24.04/WSL2. x264 usa pthreads, sem código em linguagem de montagem; freqmine usa OpenMP. As opções de compilação de compatibilidade incluem -fno-strict-aliasing e -fno-aggressive-loop-optimizations. O adaptador de marcadores de integração utiliza as posições originais da ROI; os algoritmos PARSEC foram preservados.

Os comandos configurados terminaram no Ubuntu e no gem5 com AtomicSimpleCPU, com criação real de threads. No x264, todos os bytes dos dois quadros YUV420 decodificados coincidiram exatamente com a entrada original, tanto na execução nativa quanto no gem5. Os arquivos H.264 podem ter bytes diferentes; a igualdade exigida é a dos pixels sem perdas, sem tolerância numérica. As 18 contagens do histograma freqmine coincidiram. Esses tempos funcionais não entram nas tabelas O3.

O mesmo executável ELF do x264 foi usado no Linux e no gem5; uma variável habilita apenas os marcadores gem5. A validação funcional freqmine aproveita o simulador preservado e o executável inalterado. A validação x264 e as medições usam a recompilação com duas correções SE: transferir o processo clonado ao trocar de CPU e acordar o contexto atual nas filas futex. O binário medido passou um teste com dois filhos pthread, TLS, memória compartilhada, barreira e espera pelo término das threads. Os hashes das versões usadas estão separados na proveniência.

## Método de medição

- gem5 v24.1.0.3 com o mesmo binário instrumentado das duas políticas.
- Quatro núcleos O3, 2 GHz; L1I 32 KiB e L1D 64 KiB privadas, 8 vias; L2 compartilhada 2 MiB, 16 vias; linhas de 64 bytes; sem prefetcher; 8 GiB DDR3_1600_8x8.
- Um processo compartilhado por programa, com threads reais, em vez de cópias independentes do aplicativo. Duas threads de trabalho solicitadas; contextos auxiliares e ociosidade são registrados.
- Após o marcador PARSEC de início da ROI, o núcleo 1 executa 100.000 instruções de aquecimento. Em seguida zera-se a estatística e mede-se uma janela de 300.000 instruções nesse núcleo. Os demais núcleos continuam concorrentes.
- Preparação com AtomicSimpleCPU após o marcador PARSEC até o núcleo 2 do x264, correspondente à segunda thread de trabalho, executar um milhão de instruções; no freqmine, aguarda-se mil instruções no núcleo 1 após sua preparação serial. Trocam-se os quatro núcleos para O3 antes do aquecimento e da reinicialização dos contadores. O núcleo 1 continua sendo a referência da janela O3 nos dois casos. A preparação e a troca ficam fora das métricas; as caches são preservadas e há aquecimento adicional O3.
- A janela pode ultrapassar a meta em até 15 instruções no último lote aposentado. As contagens reais por núcleo ficam em roi.json.
- config.json registra a configuração inicial, com Atomic ativo e O3 inicialmente desligado. A execução da janela O3 é conferida pelos ticks de troca em roi.json e pelos contadores system.switch_cpus*.commitStats0.numInsts, não pelo estado inicial switched_out.
- IPC agregado = soma das instruções aposentadas / ciclos simulados da janela a 2 GHz. Inclui ociosidade; não é a média dos IPCs dos núcleos ativos. O CSV também fornece IPC agregado / quatro núcleos.
- Taxa de falhas = falhas/acessos da L2. Tempo = simTicks/simFreq, restrito à janela, não o tempo total do programa.
- Arquitetura, entrada, binários e parâmetros iguais dentro de cada par. A auditoria compara também a janela efetivamente executada.

## Resultados

Valores apresentados como média ± desvio padrão amostral de três repetições.

| Programa | Política | IPC agregado | Falhas da LLC (%) | Tempo parcial (µs) |
|---|---|---:|---:|---:|
| freqmine | lru | 0.561996 ± 0.000000 | 99.954217 ± 0.000000 | 534.389500 ± 0.000000 |
| freqmine | treasure_lru | 0.561996 ± 0.000000 | 99.954217 ± 0.000000 | 534.389500 ± 0.000000 |
| x264 | lru | 3.289900 ± 0.000000 | 11.519845 ± 0.000000 | 84.241000 ± 0.000000 |
| x264 | treasure_lru | 3.289900 ± 0.000000 | 11.519845 ± 0.000000 | 84.241000 ± 0.000000 |

Variação percentual: (Treasure − LRU) / LRU × 100. Referência zero seria indicado como N/A.

| Programa | Δ IPC agregado (%) | Δ taxa de falhas (%) | Δ tempo (%) |
|---|---:|---:|---:|
| x264 | 0.000000 | 0.000000 | 0.000000 |
| freqmine | 0.000000 | 0.000000 | 0.000000 |

![Comparação PARSEC](figures/comparacao_parsec.png)

## Atividade por núcleo e contadores

| Programa | Repetição | Instruções na janela [CPU0, CPU1, CPU2, CPU3] | Evicções cruzadas | Inserções | Sobrescritas | Candidatos | Evicções sem domínio |
|---|---:|---|---:|---:|---:|---:|---:|
| freqmine | 1 | [300650, 300000, 0, 0] | 5446 | 5446 | 5446 | 0 | 4 |
| freqmine | 2 | [300650, 300000, 0, 0] | 5446 | 5446 | 5446 | 0 | 4 |
| freqmine | 3 | [300650, 300000, 0, 0] | 5446 | 5446 | 5446 | 0 | 4 |
| x264 | 1 | [0, 300000, 254289, 0] | 119 | 119 | 119 | 0 | 0 |
| x264 | 2 | [0, 300000, 254289, 0] | 119 | 119 | 119 | 0 | 0 |
| x264 | 3 | [0, 300000, 254289, 0] | 119 | 119 | 119 | 0 | 0 |

Candidatos são correspondências de identificadores de blocos, não acertos atendidos. A reinicialização dos contadores preserva o conteúdo das caches e do buffer; uma correspondência pode vir de inserção durante o aquecimento. Tráfego sem domínio reconhecido é contado separadamente. Os domínios são núcleos, mesmo quando as threads pertencem ao mesmo processo; não equivalem automaticamente a domínios de segurança.

Aliases explícitos, como cpu0|switch_cpus0, mantêm o mesmo domínio antes e depois da troca de modelo de CPU. Linhas aquecidas com Atomic preservam sua identificação na fase O3. A coleta inicial sem esses aliases foi excluída da análise de contadores.

## Interpretação e limites

As duas políticas produziram as mesmas métricas e contagens efetivas de instruções dentro de cada par. Esse resultado é coerente com uma instrumentação que mantém o LRU e não altera os dados ou a latência dos acessos. Não permite afirmar custo adicional nulo de uma defesa funcional.

As repetições usam as mesmas entradas e parâmetros determinísticos. Desvio padrão zero não mede a variabilidade de outras entradas, fases do programa ou arquiteturas. As janelas são curtas e podem refletir forte desequilíbrio de trabalho entre núcleos; consulte as contagens, sem presumir quatro núcleos computando simultaneamente.

A tentativa inicial do x264 com QP=20 apresentou diferenças nos pixels ao comparar Linux e gem5 e foi excluída. O modo QP=0 foi escolhido para permitir uma verificação exata contra a entrada. Essa escolha muda a configuração do codificador; os dados não devem ser apresentados como resultados do perfil-padrão PARSEC x264 nem extrapolados para todos os modos de compressão.

Esta etapa documenta a obtenção, compilação e execução validada do PARSEC e
acrescenta amostras de desempenho reproduzíveis. O recorte exploratório não
inclui SPEC CPU 2017, embora a proposta original a previsse; essa diferença
deve ser declarada. As janelas são curtas e o buffer não tem semântica
funcional nem latência modelada.

## Evidências

- runs.json e summary.json: execuções e agregados; results.csv: tabela para análise.
- audit.json: conferência dos pares, arquitetura, instruções, tempo e políticas.
- provenance.json: versões, fontes, hashes, validações e binários.
- x264/rep*/ e freqmine/rep*/: stats.txt, config.json, config.ini, carga de trabalho.json, roi.json e logs.
- Diretórios native_validation e gem5_validation no pacote: saídas completas e comparações de correção.
- tp2/parsec/README.md e reproduce_parsec.sh: comandos de reprodução; SPEC não é baixado pelo script.

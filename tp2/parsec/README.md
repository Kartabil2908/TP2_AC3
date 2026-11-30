# PARSEC no TP2

Esta etapa usa **x264** (pthreads) e **freqmine** (OpenMP). O x264 opera sem perdas, QP=0, nos dois primeiros quadros 640×360 da entrada simsmall; o freqmine usa simsmall completo, kosarak_250k.dat, limiar 220. Essa variante x264 não é o perfil-padrão com perdas. O código PARSEC é obtido do repositório indicado pelo tutorial do gem5, fixado no commit `153367d3056567e0f1ea56d72f80dda7337a0dad`, versão `3.0-beta-20150206`. As entradas são obtidas de um espelho do arquivo Princeton e conferidas pelo SHA-256 publicado, `378b3653d8597cad29476b20ff520bdb25b8e90269a3f044e262ff660899fed2`.

Fontes: [tutorial gem5](https://www.gem5.org/documentation/gem5art/tutorials/parsec-tutorial), [código usado](https://github.com/darchr/parsec-benchmark), [arquivo de entradas e hash publicado](https://github.com/cirosantilli/parsec-benchmark/releases/tag/3.0).

## Preparação e reprodução

O ambiente usado é Ubuntu 24.04 no WSL2, GCC/G++ 13.3 e Python 3.12. É necessário o gem5 v24.1.0.3 já compilado com o conjunto de alterações de integração do TP2 e `util/m5/build/x86/out/libm5.a`. Os diretórios de download e compilação ficam em `/home/gogota/arq3-parsec`, fora do repositório do trabalho.

Aplique a versão atual do conjunto de alterações de integração e recompile o gem5: ela inclui a transferência do ponteiro do processo clonado durante a troca de CPU em modo SE. O binário anterior dos microbenchmarks foi preservado. A partir da raiz do projeto, no Ubuntu:

```sh
python3 tp2/gem5/apply_gem5_overlay.py /caminho/gem5-v24.1.0.3
(cd /caminho/gem5-v24.1.0.3 && scons build/X86/gem5.opt -j4)
bash tp2/parsec/reproduce_parsec.sh
```

`PARSEC_ROOT`, `GEM5_ROOT` e `OUTPUT_DIR` permitem escolher os caminhos. Use uma pasta de saída nova. A execução é dividida em preparação, validação nativa, validação completa no gem5 e medições pareadas. Não é necessário instalar toda a suíte, nem executar o `install.sh` original do PARSEC.

`prepare_parsec.py` gera `installation.json` com hashes das entradas e dos executáveis. O x264 é estático, sem código em linguagem de montagem, com `-fno-fast-math -ffp-contract=off`; usa o mesmo ELF nativo e gem5. `roi_hooks_dual_mode.c` habilita os marcadores somente quando `TP2_GEM5_RUN=1`. O freqmine usa os marcadores de integração originais do TP2 em `roi_hooks.c`. Ambos usam `-fno-strict-aliasing` e `-fno-aggressive-loop-optimizations` para compatibilidade com o código antigo. Os adaptadores usam as posições originais dos marcadores de integração PARSEC e não mudam os algoritmos. Os binários e opções de compilação são idênticos dentro de cada par de políticas.

## Validação de execução

Os comandos configurados são executados até o fim no Ubuntu e no gem5 com AtomicSimpleCPU. No modo sem perdas, os dois quadros H.264 são decodificados com FFmpeg e os bytes YUV420 precisam coincidir exatamente com a entrada original. Isso verifica a saída nativa e a simulada contra a mesma referência, em vez de aceitar dois resultados igualmente errados. Arquivos comprimidos diferentes podem representar os mesmos pixels. A dependência do decodificador é fixada em `requirements-validation.txt` e instalada em um ambiente isolado pelo script de reprodução. O freqmine precisa coincidir nas 18 contagens do histograma. Os tempos dessas validações não entram nas tabelas O3.

A configuração inicial x264 QP=20 produziu pixels diferentes entre Linux e gem5. Também foi testado o mesmo ELF nas duas execuções; a diferença persistiu. Essas tentativas não são usadas nas tabelas finais. O modo sem perdas foi selecionado para obter um critério objetivo e exato de correção, sem definir uma tolerância posterior para aceitar a divergência.

## Medição

`se_parsec_roi.py` cria **um processo compartilhado**, com threads reais criadas por `clone`, em quatro núcleos O3, 2 GHz, L1I 32 KiB/L1D 64 KiB privadas, L2 compartilhada de 2 MiB/16 vias, linhas de 64 bytes, sem prefetcher e 8 GiB DDR3_1600_8x8. São solicitadas duas threads de trabalho a cada programa. O x264 pode criar contextos auxiliares; quatro núcleos provisionados não significam quatro threads de trabalho ativas.

Na preparação usa-se AtomicSimpleCPU após o marcador PARSEC. No x264 aguarda-se o núcleo 2, correspondente à segunda thread de trabalho, executar um milhão de instruções; no freqmine aguarda-se mil instruções no núcleo 1 após sua preparação serial. Trocam-se os quatro núcleos para O3CPU, e o núcleo 1 executa mais 100 mil instruções de aquecimento O3. Zera-se a estatística e mede-se uma janela de 300 mil instruções no núcleo 1, com os demais núcleos concorrentes. O validador exige atividade medida em pelo menos dois núcleos. As contagens reais, o instante da troca e os ticks ficam em `roi.json`. A preparação e a troca ficam fora da medida. O último lote pode ultrapassar a meta em até 15 instruções.

`check_thread_switch.py` verifica a correção de integração com dois filhos pthread reais: memória compartilhada, valores distintos em TLS, barreira e espera pelo término das threads precisam produzir a mesma soma no Linux e após a troca Atomic/O3 no gem5. O binário que produz as medições precisa passar esse teste. Os hashes das validações completas e da medição são registrados separadamente, pois a validação funcional original pode anteceder a correção de transferência das threads.

Os padrões são amostras curtas de validação experimental. Não representam o tempo total da aplicação nem uma caracterização de todas as suas fases. `WARMUP_INSTS` e `ROI_INSTS` podem ampliar as janelas; `REPETITIONS` e `JOBS` controlam repetições e simulações independentes simultâneas no computador hospedeiro. O paralelismo do hospedeiro não altera o número de threads simuladas.

O IPC agregado é a soma das instruções aposentadas nos quatro núcleos dividida pelos ciclos simulados da janela a 2 GHz. Isso inclui a ociosidade e evita a média de IPCs de núcleos suspensos. Também se informa esse valor dividido por quatro, como IPC por núcleo provisionado. A taxa de falhas é falhas/acessos da L2; o tempo é `simTicks/simFreq`.

`run_tp2_parsec.py` recusa validações incompletas, binários/entradas alterados e janelas com atividade em apenas um núcleo. O resultado padrão contém 12 simulações: dois programas, três repetições e duas políticas. A auditoria confere a arquitetura efetiva, a política, os parâmetros, as contagens e os pares.

O `config.json` é salvo na instanciação: mostra Atomic ativo e O3 com `switched_out=true`. O estado da janela posterior à troca é demonstrado pelos ticks em `roi.json` e pelos contadores `system.switch_cpus*.commitStats0.numInsts`. As estatísticas das CPUs Atomic não entram no IPC da janela medida.

Os prefixos de domínio usam aliases, por exemplo `cpu0|switch_cpus0`: as duas representações do mesmo núcleo pertencem ao domínio 0. Isso preserva os proprietários das linhas e entradas do buffer carregadas antes da troca. Outras origens não reconhecidas continuam contadas separadamente, sem inferência de domínio. O script de execução executa uma cópia congelada da configuração em `config_source.py`, com seu hash preservado.

## Limites

O buffer Treasure-LRU continua sendo instrumentação de identificadores de blocos. Não atende dados, não modela uma defesa funcional e não valida segurança. Os domínios são núcleos: threads do mesmo processo em núcleos diferentes não são necessariamente domínios de segurança distintos. Contadores de correspondência são candidatos, não acertos atendidos. SPEC permanece fora desta etapa.

O script de execução antigo `run_tp2_workloads.py` é um esboço genérico e não deve ser usado para substituir este teste multithread validado.

# Experimentos do TP2 no gem5

Esta pasta contém as alterações de integração e os scripts de execução dos
experimentos no gem5 `v24.1.0.3`. A política é um protótipo de instrumentação:
mantém a substituição LRU e registra evicções entre domínios de núcleos,
além de correspondências posteriores de identificadores no buffer.
Os contadores `candidate_hits` **não** representam acertos da LLC atendidos
pelo buffer. O protótipo não restaura dados nem altera a latência dos acessos;
portanto, não valida a eficácia de segurança do TreasureCache.

## Etapa PARSEC

Os programas x264 e freqmine do PARSEC foram obtidos e compilados para o projeto.
Use o [procedimento específico do PARSEC](../parsec/README.md), que inclui
validação das saídas nativas e simuladas e configuração com threads reais
em um processo compartilhado. O script genérico de cargas descrito abaixo
continua sendo um esboço para preparar o SPEC; não substitui o procedimento
PARSEC validado.

As alterações de integração também preservam os ponteiros dos processos
clonados em modo SE durante a troca de CPU e direcionam os despertares futex
ao contexto de thread ativo. Recompile o gem5 depois de aplicar essa atualização.
O executável original dos microbenchmarks e suas evidências foram preservados
separadamente.

## Requisitos

- Cópia limpa do gem5 na versão `v24.1.0.3`, compilada para X86 com `O3CPU`.
- Linux ou WSL com as dependências de compilação do gem5.
- Executável Linux x86-64 de `tp2/benchmarks/matrix_stride.c`.
- Python 3.8 ou mais recente para os scripts de integração e execução.

As suítes SPEC CPU e PARSEC citadas na proposta não são distribuídas neste
repositório. O SPEC exige acesso autorizado; o PARSEC é obtido separadamente
pelo procedimento próprio. O script de matriz executa apenas o microbenchmark
incluído no projeto.

## Compilação e execução

Na raiz do repositório, em Linux ou WSL, adapte os caminhos e execute:

```sh
python3 tp2/gem5/apply_gem5_overlay.py /path/to/gem5-v24.1.0.3
cd /path/to/gem5-v24.1.0.3
scons build/X86/gem5.opt -j"$(nproc)"
scons -C util/m5 build/x86/out/libm5.a -j2
cd /path/to/TP2_AC3
make -C tp2/benchmarks matrix_stride_gem5 \
  M5_INCLUDE=-I/path/to/gem5-v24.1.0.3/include \
  M5_LIB=/path/to/gem5-v24.1.0.3/util/m5/build/x86/out/libm5.a
python3 tp2/gem5/run_tp2_matrix.py \
  --gem5-root /path/to/gem5-v24.1.0.3 \
  --gem5-bin /path/to/gem5-v24.1.0.3/build/X86/gem5.opt \
  --benchmark /path/to/TP2_AC3/tp2/benchmarks/matrix_stride_gem5 \
  --output-dir /path/to/results/tp2-matrix \
  --work-markers --warmup-insts 100000 --roi-insts 300000
```

Para preparar o uso futuro do script genérico, copie
`tp2/gem5/workloads.example.json` para um manifesto privado com os caminhos
reais dos executáveis, as licenças e os identificadores das entradas.
Esse procedimento ainda precisa ser validado com o SPEC. Para o PARSEC,
use o procedimento específico indicado acima.

```sh
python3 tp2/gem5/run_tp2_workloads.py \
  --gem5-root /path/to/gem5-v24.1.0.3 \
  --gem5-bin /path/to/gem5-v24.1.0.3/build/X86/gem5.opt \
  --manifest /path/to/workloads.json \
  --output-dir /path/to/results/tp2-full

python3 tp2/gem5/analyze_tp2_runs.py \
  --runs-json /path/to/results/tp2-full/runs.json \
  --output-dir /path/to/results/tp2-analysis
```

O analisador produz `summary.json`, `results.csv` e `results.md` a partir de
arquivos `stats.txt` reais do gem5. Não são inventados resultados quando faltam
estatísticas ou pares de políticas. Consulte também
`tp2/documentacao/TP2_CHECKLIST.md`.

O script de matriz executa pares em modo SE com dois núcleos, L1 privadas,
L2 compartilhada de 2 MiB, `O3CPU` e linhas de 64 bytes. Os núcleos 0 e 1
executam processos independentes de uma thread, com saltos de acesso diferentes.
A configuração `se_matrix_roi.py` usa O3CPU durante toda a execução: ambos
os núcleos aquecem antes da reinicialização dos contadores, e o núcleo 0
delimita a região de interesse por uma quantidade fixa de instruções.
O núcleo 1 continua executando concorrentemente. As duas contagens efetivas
são salvas em `roi.json`.

São registrados tempo simulado, IPC por núcleo, acessos e falhas da L2,
contadores da política e variações percentuais. As saídas originais do gem5
e o `stats.txt` permanecem na pasta de cada execução. A pasta de saída deve
ser nova. Consulte `--help` para ajustar dimensões da matriz, repetições,
parâmetros das caches e limite de instruções.

Esse script não executa SPEC/PARSEC nem mede a latência de um buffer que
fornece dados. Essas limitações devem ser consideradas antes de apresentar
a avaliação integral do TP2 como concluída.

## Verificações locais

No PowerShell, com compiladores C++17 e C11 disponíveis:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\tp2\tests\run_matrix_stride_tests.ps1
python -m unittest discover -s tp2/tests -p "test_*.py"
```

## Experimentos reproduzíveis de microbenchmarks

O WSL2 com Ubuntu 24.04 foi verificado em 29/11/2026. O diagnóstico antigo
sobre virtualização no firmware não descreve um bloqueio atual. A cópia
original do gem5 foi preservada; o experimento v24.1.0.3 usa uma árvore de
trabalho isolada:

```text
/home/gogota/arq3-gem5-test/gem5-tp2-v24.1.0.3
```

Depois de compilar essa cópia com as alterações de integração, execute na raiz
do projeto:

```sh
bash tp2/gem5/reproduce_microbenchmarks.sh
```

`GEM5_ROOT` seleciona outra cópia verificada da mesma versão com as alterações.
`OUTPUT_DIR` define uma pasta de destino nova. O script compila um executável
estático com marcadores gem5, executa os testes locais e realiza três
repetições de três cenários de matriz e de um diagnóstico de colisão.
Cada cenário compara LRU e a instrumentação Treasure-LRU, totalizando
24 simulações na configuração padrão.

| Cenário | Matriz por processo | Salto de acesso CPU0/CPU1 | Alocação por processo |
|---|---|---|---|
| `llc_resident` — residente na LLC | 64 x 1024 | 1 / 16 | 512 KiB |
| `sequential` — sequencial | 256 x 2048 | 1 / 16 | 4 MiB |
| `strided` — com saltos | 256 x 2048 | 16 / 1 | 4 MiB |

O teste adicional `domain_collision`, em C, usa 16 endereços de leitura
volátil por núcleo. `se_collision_roi.py` mapeia regiões físicas distintas
para direcionar as 32 linhas ao conjunto 2016 da LLC. Cada núcleo excede
as oito vias do conjunto da sua L1, e os dois disputam o mesmo conjunto de
16 vias da LLC, sem reduzir a cache. É um diagnóstico artificial, não uma
aplicação natural ou um substituto de SPEC/PARSEC. Os endereços mapeados
ficam em `roi.json`.

O diagnóstico exige valores positivos de evicções cruzadas, inserções,
sobrescritas FIFO válidas e correspondências de identificadores. Evicções
sem domínio reconhecido são contadas separadamente; não são classificadas
por suposição como cruzadas. Uma sobrescrita não comprova ocupação
permanentemente máxima. As matrizes continuam úteis mesmo quando não
produzem evicções cruzadas na janela medida.

O aquecimento padrão é de pelo menos 100 mil instruções O3 por núcleo após
os dois marcadores de inicialização. A janela mede 300 mil instruções no
núcleo 0. Ajuste esses valores com `WARMUP_INSTS`, `ROI_INSTS` e `REPETITIONS`.
São amostras curtas, não execuções completas das aplicações.

A máquina usa 2 GHz, L1I de 32 KiB e L1D de 64 KiB por núcleo, L1 de oito vias,
L2 compartilhada de 2 MiB e 16 vias, linhas de 64 bytes, busca antecipada
desativada e memória de 8 GiB DDR3_1600_8x8. Os parâmetros são iguais dentro
de cada par. Não há avanço rápido Atomic nem troca de modelo de CPU nessa
configuração de matriz.

A inicialização usa `m5_work_begin` e `m5_work_end`. Somente a configuração
do simulador reinicializa as estatísticas, sem reinicializações independentes
por processo. A ROI precisa terminar no evento explícito de instruções;
o encerramento antecipado da carga invalida a execução. `--maxinsts` é uma
opção antiga que equivale a aquecimento mais ROI; prefira `--roi-insts`.

`runs.json` preserva repetições, caminhos relativos das estatísticas,
identificadores dos executáveis e configurações e a lista das suítes
indisponíveis. O analisador gera resultados por repetição, médias e desvios
padrão amostrais em `summary.json`. `analysis/` preserva as três matrizes;
`runs_complete.json` e `analysis_complete/` consolidam os quatro cenários.
`audit_tp2_results.py` compara o hardware efetivo em `config.json`, as
políticas, as janelas de instruções e o tempo da ROI com as estatísticas brutas.

Uma referência com zero falhas gera variação percentual indefinida, indicada
por N/A. O tempo usa `simTicks/simFreq` quando disponível. O CSV distingue
`miss_delta`, variação na contagem de falhas, de `miss_rate_delta`, variação
na taxa de falhas. Os identificadores técnicos dos arquivos permanecem iguais;
os textos e as tabelas de leitura são apresentados em português do Brasil.

Para gerar figuras, use um ambiente Python com Matplotlib e NumPy:

```sh
python3 tp2/gem5/plot_tp2_results.py \
  --summary /path/to/run/analysis_complete/summary.json \
  --output-dir /path/to/run/figures

python3 tp2/gem5/write_tp2_report.py --results /path/to/run
```

As versões das dependências dos gráficos estão fixadas em
`requirements-plots.txt`. Elas podem ser instaladas em um ambiente virtual
próprio e não são necessárias para compilar ou executar o gem5. Os gráficos
foram gerados em um ambiente Python isolado no Windows, a partir dos mesmos
arquivos JSON portáveis.

O buffer associa os nomes dos requisitantes a prefixos explícitos de núcleo,
como `cpu0` e `cpu1`; o gem5 remove o nome System do registro de requisitantes.
Cache de instruções, cache de dados e unidades de tradução de endereços de
um núcleo pertencem ao mesmo domínio. Requisitantes desconhecidos são
contados separadamente. Testes C++ verificam essa associação, inclusive a
distinção entre `cpu1` e `cpu10`. A convenção não comprova isolamento entre
processos.

O instalador verifica todos os destinos antes de gravar. Pode conferir
alterações já aplicadas e atualizar a versão original do projeto; rejeita
modificações não reconhecidas. Use `--check` para verificar sem gravar e
recompile o gem5 depois de atualizar a integração.

O SPEC CPU 2017 continua pendente. O PARSEC foi executado pelo procedimento
específico, com as variantes, validações e limitações documentadas no
[relatório PARSEC](../documentacao/resultados_parsec/relatorio_parsec.md).

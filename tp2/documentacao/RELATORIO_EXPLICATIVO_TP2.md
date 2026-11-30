# Relatório do TP2 — O que era para fazer e o que fizemos

Atualizado em 30/11/2026.

## 1. Qual era a ideia do trabalho

O trabalho propunha comparar duas políticas de cache: **LRU tradicional** e **Treasure-LRU**.

A pergunta era: quanto a proteção oferecida pelo Treasure-LRU custaria em desempenho quando os programas fizessem poucos ou muitos acessos à memória?

Esse custo adicional é chamado de **overhead**. Por exemplo, se uma proteção faz o mesmo programa levar mais tempo, ela introduz um custo de desempenho.

A hipótese da proposta era de impacto pequeno em programas mais voltados ao processamento e de impacto maior em programas que pressionassem a memória e o buffer auxiliar. Essa hipótese ainda não foi confirmada pelo protótipo atual.

## 2. O que era para fazer

- Preparar o simulador gem5 com núcleos O3, caches privadas L1 e uma cache L2 compartilhada.
- Usar o LRU como referência de comparação.
- Integrar o Treasure-LRU com um buffer auxiliar de 16 entradas.
- Criar testes de matriz para provocar acessos e conflitos na memória.
- Executar os programas `x264` e `freqmine` do PARSEC.
- Executar `mcf`, `gcc` e `perlbench` do SPEC CPU 2017.
- Medir IPC, taxa de falhas da cache e tempo simulado.
- Guardar código, configurações, entradas, comandos e resultados para permitir a reprodução.

## 3. O que significa cada coisa

### Cache, L1, L2 e LLC

A **cache** é uma memória pequena e rápida que mantém cópias de dados e instruções usados pelo processador.

Na máquina simulada, cada núcleo tem sua própria **L1I**, para instruções, e **L1D**, para dados. A **L2** é compartilhada entre os núcleos. Como ela é a última cache dessa configuração antes da memória principal, também é chamada de **LLC**.

Uma **linha de cache** é o bloco de dados armazenado e transferido de uma vez. Nos testes, cada linha tem 64 bytes.

### Acerto, falha e evicção

- **Acerto (hit):** o dado foi encontrado na cache consultada.
- **Falha (miss):** o dado não estava nessa cache e precisa ser buscado em outro nível.
- **Evicção:** uma linha foi retirada da cache para abrir espaço.
- **Evicção cruzada:** um núcleo provoca a retirada de uma linha identificada como pertencente a outro núcleo, conforme os rótulos usados na instrumentação.

### LRU, FIFO e buffer auxiliar

O **LRU** escolhe para retirada a linha menos recentemente utilizada. Ele foi a referência dos experimentos.

O **FIFO** retira primeiro a entrada que chegou primeiro. Essa regra organiza as 16 posições do buffer auxiliar.

Na proposta, o **buffer auxiliar Treasure** deveria reter temporariamente dados removidos e participar do mecanismo de ocultação das evicções. A intenção era dificultar ataques que observam efeitos da cache, como diferenças no tempo de acesso.

**No código atual, o buffer guarda identificadores de blocos e metadados, não os dados completos.** Esse identificador também é chamado de tag. Uma correspondência no buffer é registrada como um candidato, mas não significa que o buffer forneceu os dados ao processador.

### ChampSim e gem5

O **ChampSim** foi usado na etapa preliminar, com traces: registros de atividade de programas coletados anteriormente.

O **gem5** é o simulador principal do TP2. Ele executa os programas e modela processador, caches e memória. Os resultados apresentados abaixo são os do gem5; os resultados antigos do ChampSim não foram somados a eles.

O **WSL2** permite executar o Ubuntu dentro do Windows. Foi nesse ambiente que preparamos e executamos os testes.

### O3, Atomic e SE

- **O3CPU:** modelo detalhado de processador com execução fora de ordem, usado nas medições de desempenho.
- **AtomicSimpleCPU:** modelo mais simples, usado na preparação e na validação funcional dos programas.
- **SE:** modo em que o gem5 executa aplicações emulando serviços do sistema, sem simular um sistema operacional completo.

### Benchmark, processo e thread

Um **benchmark** é um programa ou teste usado para avaliar um sistema. Um **microbenchmark** é um teste pequeno, criado para exercitar um comportamento específico.

Um **processo** é uma instância de programa em execução. **Threads** são fluxos de execução dentro de um processo que podem compartilhar memória. Os **núcleos** executam essas threads.

PARSEC e SPEC são coleções de benchmarks. Neste recorte exploratório,
executamos dois programas do PARSEC. O SPEC, previsto na proposta original,
foi excluído do escopo atual e não é coberto pelos resultados apresentados.

### Aquecimento, ROI e métricas

O **aquecimento** deixa o programa começar a trabalhar e preencher as caches antes da coleta.

A **ROI**, região de interesse, é o trecho escolhido para medir. No início dela, zeramos os contadores, preservando os conteúdos das caches e do buffer.

- **IPC:** instruções concluídas por ciclo simulado.
- **Taxa de falhas da LLC:** porcentagem dos acessos à L2 que não encontraram a linha nela.
- **Tempo simulado:** duração da janela na máquina modelada. Não é o tempo que o computador levou para rodar o simulador.
- **µs:** microssegundo, equivalente a um milionésimo de segundo.

## 4. O que fizemos na prática

### Ambiente e código

- Preparamos o Ubuntu 24.04 no WSL2 e as ferramentas de compilação.
- Compilamos o gem5 na versão `v24.1.0.3`.
- Integramos o buffer FIFO de 16 identificadores de blocos e os contadores à LLC.
- Mantivemos o comportamento efetivo do LRU no protótipo.
- Corrigimos a identificação dos núcleos antes e depois da troca Atomic/O3.
- Corrigimos problemas de associação de processos e sincronização das threads nessa troca.
- Preservamos versões, código e registros das execuções.

### Configuração da máquina simulada

| Componente | Configuração |
|---|---|
| Núcleos | 2 nos microbenchmarks; 4 provisionados no PARSEC |
| Frequência | 2 GHz |
| L1 por núcleo | 32 KiB de instruções e 64 KiB de dados, 8 vias |
| L2 compartilhada | 2 MiB, 16 vias |
| Linha de cache | 64 bytes |
| Memória | 8 GiB, DDR3_1600_8x8 |
| Buffer instrumentado | FIFO de 16 identificadores de blocos |

O hardware e as entradas foram mantidos iguais dentro de cada par LRU/protótipo.

## 5. Testes de matriz

Executamos quatro cenários:

| Cenário | Para que serve |
|---|---|
| `llc_resident` | Trabalhar com matrizes de 512 KiB por processo, que cabem na LLC no conjunto avaliado. |
| `sequential` | Pressionar a memória com matrizes de 4 MiB por processo e percursos parametrizados. |
| `strided` | Alterar os saltos de acesso às matrizes maiores. |
| `controlled_collision` | Forçar 32 linhas a disputar um conjunto de 16 vias, acionando a instrumentação. |

Foram **24 simulações aceitas**: quatro cenários, três repetições e duas políticas.

Esses testes usam dois processos independentes, cada um com uma thread. Após a inicialização, cada núcleo executa pelo menos 100 mil instruções de aquecimento O3. A janela medida tem como referência 300 mil instruções no núcleo 0; o outro continua executando.

### Resultados dos microbenchmarks

Os valores abaixo são médias de três repetições e foram iguais para LRU e protótipo.

| Cenário | IPC médio dos dois núcleos | Falhas da LLC (%) | Tempo da ROI (µs) |
|---|---:|---:|---:|
| `llc_resident` | 1,605268 | 0,000 | 59,9825 |
| `sequential` | 0,318881 | 100,000 | 376,6035 |
| `strided` | 0,337426 | 100,000 | 605,8985 |
| `controlled_collision` | 1,101314 | 59,694 | 136,3430 |

A taxa de 100% se refere aos acessos que chegaram à LLC durante a janela, não a todos os acessos do programa em toda a hierarquia.

O diagnóstico de colisão registrou, por repetição, 10.395 evicções cruzadas, 10.395 inserções, uma sobrescrita FIFO e 10.395 candidatos. Também houve 24.406 evicções sem domínio reconhecido, contadas separadamente.

Isso comprova o acionamento dos contadores. Não comprova fornecimento de dados pelo buffer ou bloqueio de ataques. Uma sobrescrita também não significa ocupação permanentemente máxima.

## 6. Testes com PARSEC

Baixamos o código e as entradas, compilamos os programas e conferimos suas respostas antes de aceitar as medições.

### freqmine

O `freqmine` procura padrões frequentes em dados. Usamos a entrada `simsmall` completa, `kosarak_250k.dat`, com 250 mil transações, limiar 220 e duas threads OpenMP.

As 18 contagens finais do histograma coincidiram entre a referência nativa e o gem5.

### x264

O `x264` codifica vídeo. Usamos os dois primeiros quadros 640 × 360 da entrada `simsmall`, em modo sem perdas, `QP=0`.

Os pixels dos quadros decodificados coincidiram exatamente com a entrada original, tanto no Ubuntu quanto no gem5. Os arquivos comprimidos podem ter bytes diferentes e ainda representar os mesmos pixels.

Uma tentativa anterior com `QP=20` apresentou diferenças nos pixels e foi descartada. Portanto, o resultado aceito é de uma **variante reduzida sem perdas**, não do perfil-padrão com perdas do PARSEC.

### Como medimos

Foram **12 simulações aceitas**: dois programas, três repetições e duas políticas.

Cada programa executa em um processo com threads reais e memória compartilhada. Foram provisionados quatro núcleos e solicitadas duas threads de trabalho. Isso não significa quatro núcleos ativos ao mesmo tempo.

Após a preparação Atomic e a troca para O3, usamos 100 mil instruções de aquecimento no núcleo 1 e uma janela de 300 mil instruções nesse núcleo. As instruções dos demais núcleos também foram registradas. No x264, aguardamos atividade da segunda thread de trabalho antes da troca para O3.

### Resultados do PARSEC

Os valores abaixo são médias de três repetições e foram iguais para LRU e protótipo.

| Programa | IPC agregado | Falhas da LLC (%) | Tempo da ROI (µs) |
|---|---:|---:|---:|
| `freqmine` | 0,561996 | 99,954217 | 534,3895 |
| `x264` sem perdas | 3,289900 | 11,519845 | 84,2410 |

Aqui o IPC é **agregado**: soma das instruções de todos os núcleos dividida pelos ciclos transcorridos. Ele tem definição diferente do IPC médio usado na tabela dos microbenchmarks.

Por repetição, o `freqmine` registrou 5.446 evicções cruzadas, inserções e sobrescritas; o `x264` registrou 119 de cada. Ambos tiveram zero candidatos de identificadores de blocos nessas janelas. Houve quatro evicções sem domínio reconhecido no `freqmine` e nenhuma no `x264`.

## 7. Como conferimos os resultados

- Foram aprovados **43 testes Python**, além de verificações C++ e um teste de integração de threads.
- Conferimos as saídas dos programas no Ubuntu e no gem5 funcional.
- Auditamos hardware, entradas, políticas, instruções e tempo de cada par.
- Guardamos os arquivos brutos e separamos os pilotos descartados das medições aceitas.

Os 43 testes verificam partes do software; eles não são 43 benchmarks. As 36 simulações aceitas são as medições de desempenho, sem contar pilotos e validações funcionais adicionais.

As repetições produziram métricas idênticas, com desvio padrão zero, nas condições fixas do simulador. Isso demonstra repetibilidade dessas execuções, não comportamento idêntico para outras entradas ou fases dos programas.

## 8. O que significa cada arquivo de resultado

| Arquivo | Conteúdo |
|---|---|
| `stats.txt` | Estatísticas originais do gem5. |
| `run.log` | Comando executado, andamento e mensagens de erro. |
| `config.json` e `config.ini` | Configuração inicial da máquina simulada. |
| `roi.json` | Limites da janela e instruções efetivamente executadas por núcleo. |
| `workload.json` | Parâmetros da carga executada. |
| `runs.json` | Relação das execuções. |
| `summary.json` e `results.csv` | Resultados consolidados para análise. |
| `audit.json` | Conferência dos pares experimentais. |
| `provenance.json` e `environment.json` | Fontes, versões e identificação dos arquivos por hashes. |
| `native_validation/` e `gem5_validation/` | Evidências de validação das respostas dos programas. |

Um hash SHA-256 funciona como uma impressão digital para identificar o arquivo usado. No PARSEC, a configuração inicial mostra Atomic; a troca e a janela O3 são verificadas nos registros de execução e nos contadores correspondentes.

## 9. Etapa funcional em Ruby (`MESI_Two_Level`) e limites do estudo

Para superar a limitação da instrumentação `ClassicCache` (que apenas contava `candidate_hits` sem devolver bytes nem alterar latência), foi implementada uma prova de conceito funcional em **gem5 Ruby (`MESI_Two_Level`)** com `RubyTreasureBuffer` integrado ao controlador L2 e protocolo `ACK_EXIST`/`ACK_NOTEXIST` na L1.

Os resultados completos estão em [`resultados_treasurecache_ruby/relatorio_treasurecache_ruby.md`](./resultados_treasurecache_ruby/relatorio_treasurecache_ruby.md) e no [`RELATORIO_CONSOLIDADO_TP2.md`](./RELATORIO_CONSOLIDADO_TP2.md):
- **Correção:** `errs = 0` na leitura de volta após evicção limpa e sobrescrita suja (`dirtyOverwrites = 2`).
- **Temporização:** `15` ciclos (LLC), `16` ciclos (buffer com `hit_latency = 2`, ou `15` com `hit_latency = 0`) e `33` ciclos (memória).
- **Mitigação:** acurácia do observador no limiar DRAM (`28` ciclos) reduzida de `100,0%` para `50,0%` (equivalente ao acaso), mantendo separabilidade residual de `1` ciclo (`85%`–`90%`) sob observação ideal sem ruído.
- **Custo (`O3CPU`):** `+40,9%` de IPC em `controlled_collision` e `+6,7%` em `matrix_strided`, com `99,92%` das evicções filtradas nesta última.

Como limites, permanecem: (i) exclusão do `SPEC CPU 2017`, (ii) uso de cargas sintéticas em modo SE na etapa Ruby, (iii) ausência de `clflush` em tempo constante e (iv) janelas curtas nas medições exploratórias.

## 10. O que podemos concluir e colocar no artigo

Podemos apresentar tanto o recorte exploratório (`ClassicCache`, **36 simulações aceitas** em microbenchmarks e PARSEC) quanto a demonstração funcional completa em Ruby (`MESI_Two_Level`, critérios A–D).

É essencial manter a distinção entre as duas frentes: as 36 simulações em `ClassicCache` validam a metodologia pareada e a instrumentação de domínios, enquanto a extensão em Ruby comprova o fornecimento real de dados pelo buffer, a redução da lacuna temporal entre LLC e DRAM e o custo medido em `O3CPU` nas cargas sintéticas avaliadas.

## 11. De onde vieram as informações

- Proposta original: `AC3___TP2.pdf`, especialmente as partes de metodologia e cargas de trabalho.
- Relatório e estatísticas dos microbenchmarks: [`resultados_microbenchmarks/relatorio_microbenchmarks.md`](./resultados_microbenchmarks/relatorio_microbenchmarks.md).
- Relatório, estatísticas e validações PARSEC: [`resultados_parsec/relatorio_parsec.md`](./resultados_parsec/relatorio_parsec.md).
- Demonstração funcional em gem5 Ruby: [`resultados_treasurecache_ruby/relatorio_treasurecache_ruby.md`](./resultados_treasurecache_ruby/relatorio_treasurecache_ruby.md).
- Consolidação e verificação: [`RELATORIO_CONSOLIDADO_TP2.md`](./RELATORIO_CONSOLIDADO_TP2.md) e [`TP2_CHECKLIST.md`](./TP2_CHECKLIST.md).

O relatório de microbenchmarks cobre somente as 24 simulações daquela etapa;
as 12 simulações PARSEC estão documentadas separadamente. SPEC não faz parte
do recorte atual e permanece uma diferença explícita em relação à proposta
original, não uma medição pendente.

# Comparativo das medições do TP1 e do TP2

## Objetivo e escopo

Este relatório compara os resultados históricos do Treasure-LRU no TP1 com as
medições já registradas no TP2 em duas etapas: o recorte exploratório
`ClassicCache` (36 simulações) e a prova de conceito funcional em gem5 Ruby
(`MESI_Two_Level`). Os números originais do TP1 e das 36 execuções `ClassicCache`
são preservados integralmente; não foram convertidos `candidate_hits` antigos em
hits funcionais.

Os resultados permitem comparar a evolução metodológica entre as etapas, mas não
constituem uma comparação quantitativa direta de números absolutos entre TP1 e
TP2: os simuladores, as cargas, as configurações e as janelas são diferentes.

## Metodologias

| Aspecto | TP1 (ChampSim) | TP2 Exploratório (`ClassicCache`) | TP2 Funcional (`Ruby MESI_Two_Level`) |
|---|---|---|---|
| Simulador | ChampSim, baseado em traces | gem5 v24.1.0.3, SE com X86 O3 | gem5 v24.1.0.3, SE com TimingSimpleCPU (A–C) e O3 (D) |
| Cargas reportadas | `stress` sintético e `600.perlbench_s-210B` | 4 microbenchmarks, `freqmine` simsmall e `x264` reduzido | `roundtrip_test`, `timing_bench`, `mitigation_bench`, `controlled_collision` e `matrix_strided` |
| Medição | `stress`: 10 mil insts; `base`: 5 milhões | ROI de 300 mil insts, 3 repetições por carga e política | A–C: rodadas controladas; D: ROI de 200 mil insts após 50 mil de aquecimento |
| Buffer e coerência | Apenas tags e domínios (dados históricos pré-revisão) | Apenas tags e domínios na política de substituição | `DataBlock` completo (64 B), `ACK_EXIST`/`ACK_NOTEXIST`, `security_domain_list`, latência modelada |

No TP2, os microbenchmarks usam dois núcleos; o PARSEC provisiona quatro
núcleos e executa threads reais. A configuração do TP1 não é equivalente a
essas configurações.

## Resultados do TP1

Os valores de ciclos, IPC e falhas são iguais entre LRU e Treasure-LRU em cada
par preservado.

| Cenário | Instruções medidas | IPC LRU / Treasure-LRU | Falhas LLC LRU / Treasure-LRU | Ciclos LRU / Treasure-LRU | Diferença observada |
|---|---:|---:|---:|---:|---:|
| `stress` | 10.000 | 0,00861 / 0,00861 | 9.688 / 9.688 (100%) | 1.161.426 / 1.161.426 | 0% |
| `base` (`600.perlbench_s-210B`) | 5.000.000 | 1,857 / 1,857 | 848 / 848 (100%) | 2.692.632 / 2.692.632 | 0% |

No cenário `stress`, a instrumentação histórica registra 10.173 inserções e
10.162 correspondências candidatas. No trace `base`, registra zero inserções
e zero candidatos. Esses contadores não significam que dados foram atendidos
pelo buffer. O relatório do TP1 também informa que os logs precedem uma
correção de evicções entre domínios no código-fonte recuperado; portanto, são
evidência histórica, não validação da versão corrigida.

### Correção da interpretação apresentada no TP1

A igualdade do IPC no cenário `base` sustenta somente que, nessa execução
específica, não foi observada diferença de IPC entre as duas políticas. Ela
não demonstra que uma defesa funcional tenha custo zero.

A afirmação de “mitigação ativa” baseada nos 10.162 `candidate_hits` não é
sustentada pelo que o código registra. O buffer do TP1 guarda identificador do
bloco e domínio; `lookup` compara esses metadados e o contador é incrementado
quando há uma correspondência da tag no mesmo domínio. Não há leitura dos
dados armazenados, resposta da falta a partir do buffer ou medição de latência
que demonstre que o atacante perdeu sua referência temporal. Além disso, o
próprio relatório do TP1 classifica o `stress` como execução de um único
CPU/domínio e os logs como anteriores à correção do filtro entre domínios.
Assim, os 10.173 registros não provam evicções legítimas entre domínios.

## Resultados do TP2

Em todas as cargas abaixo, os relatórios apresentam os mesmos valores de IPC,
taxa de falhas e tempo simulado para LRU e Treasure-LRU nas três repetições.
As métricas da tabela são, portanto, os valores comuns aos dois lados do par.

| Carga | IPC | Falhas LLC | Tempo da ROI |
|---|---:|---:|---:|
| `llc_resident` | 1,605268 | 0,000% | 59,9825 µs |
| `sequential` | 0,318881 | 100,000% | 376,6035 µs |
| `strided` | 0,337426 | 100,000% | 605,8985 µs |
| `controlled_collision` | 1,101314 | 59,694% | 136,3430 µs |
| `freqmine` simsmall | 0,561996 | 99,954217% | 534,3895 µs |
| `x264` reduzido, sem perdas | 3,289900 | 11,519845% | 84,2410 µs |

As taxas e tempos são definidos nos relatórios originais. O IPC dos
microbenchmarks é a média dos dois núcleos; o IPC PARSEC é agregado sobre os
núcleos provisionados. Não se deve comparar esses IPCs diretamente entre si,
nem com os do TP1.

### O que o TP2 corrige — e o que não corrige

O TP2 melhora a instrumentação experimental: associa requisitantes a domínios
de CPU explicitamente, contabiliza origens desconhecidas separadamente e
reporta contadores da região de interesse. Por isso, suas estatísticas são
mais adequadas para descrever evicções e correspondências candidatas nas
simulações realizadas.

Isso não transforma uma correspondência de tag em um hit servido. No gem5,
`notifyMiss` consulta o buffer sombra e atualiza contadores; não fornece os
dados à requisição. O TP2, portanto, corrige a forma de medir e de relatar
parte da instrumentação, mas **não corrige a ausência de um buffer funcional
nem comprova mitigação de canal lateral**. As métricas iguais entre LRU e
Treasure-LRU continuam significando apenas que não houve diferença observada
nessas métricas e janelas com a implementação instrumentada.

## Etapa funcional do TP2 (`Ruby MESI_Two_Level`)

A extensão em gem5 Ruby fecha a lacuna apontada no TP1 e no TP2 exploratório:

| Critério | Carga / Configuração | Linha de base (`LRU`) | `TreasureCache` funcional |
|---|---|---:|---:|
| **A. Correção** | `roundtrip_test` (limpa + suja) | `errs = 0`, `bufferDataReturns = 0` | `errs = 0`, `bufferDataReturns = 34`, `dirtyOverwrites = 2` |
| **B. Temporização** | `timing_bench` (`TimingSimpleCPU`) | LLC `15` / Buffer `33` / Memória `33` ciclos | LLC `15` / Buffer `16` (`lat=2`) ou `15` (`lat=0`) / Memória `33` ciclos |
| **C. Mitigação** | `mitigation_bench` (limiar DRAM 28 ciclos) | Acurácia **100,0%** (`19,4` vs `37,0` ciclos) | Acurácia **50,0%** (`19,6` vs `20,0` ciclos); `85%`–`90%` no limiar oráculo de 1 ciclo |
| **D. Custo (`O3CPU`)** | `controlled_collision` | IPC `0,110683`, `194.960` acessos DRAM | IPC `0,155989` (**+40,9%**), `454.870` hits no buffer, `0` DRAM |
| **D. Custo (`O3CPU`)** | `matrix_strided` (`256x2048`, `16/1`) | IPC `0,481281`, `55.160` acessos DRAM | IPC `0,513448` (**+6,7%**), `99,92%` evicções filtradas, `0` descartes |

![Comparativo de IPC absoluto por etapa](./figures_comparativo/comparativo_ipc_tp1_tp2.png)

![Variação relativa de IPC entre as etapas](./figures_comparativo/evolucao_ipc_relativo.png)

![Comparativo entre correspondência de tag, retorno de dados e mitigação](./figures_comparativo/comparativo_evidencias_tp1_tp2.png)

## Comparação e interpretação

O resultado comum às duas etapas é que a política Treasure-LRU medida
preservou o comportamento efetivo de LRU: em cada comparação pareada, IPC,
falhas de LLC e ciclos ou tempo de ROI não apresentaram diferença observada.
Isso é coerente com as implementações avaliadas, que instrumentam eventos e
identificadores sem alterar a regra efetiva de substituição.

O perfil de falhas varia conforme a carga. Por exemplo, o `llc_resident` do
TP2 não apresentou falhas na ROI, enquanto `sequential` e `strided` tiveram
100%. Isso caracteriza esses workloads e suas configurações; não indica que
uma etapa superou a outra.

Não é válido concluir que o TP2 teve IPC maior ou menor que o TP1 a partir dos
números absolutos. ChampSim e gem5 modelam a execução de formas diferentes; o
TP1 usa traces e configurações próprias, enquanto o TP2 usa simulação SE com
O3 e cargas diferentes. As contagens de instruções e as janelas também não
coincidem, e o TP1 não apresenta tempo simulado em unidades comparáveis.

Também não se devem comparar diretamente as contagens `candidate_hits` entre
as etapas. No TP1, os contadores preservados incluem aquecimento e pertencem
ao código histórico anterior à correção entre domínios. No TP2, os contadores
são apresentados para a ROI e seguem outra integração. Em ambas as etapas,
uma correspondência de identificadores não representa dados servidos pelo
buffer, mitigação de ataque ou latência de uma defesa funcional.

## Conclusão

Em síntese, a evolução entre as etapas é nítida:

1. **TP1 (ChampSim):** registrou `10.162` `candidate_hits` no cenário `stress` sem retorno de dados nem separação válida entre domínios; a afirmação do slide de "mitigação ativa" não se sustenta nos logs preservados.
2. **TP2 Exploratório (`ClassicCache`):** corrigiu a atribuição explícita de domínios e a medição em ROI em 36 execuções pareadas, confirmando variação de `0%` entre LRU e instrumentação sem retorno de dados.
3. **TP2 Funcional (`Ruby MESI_Two_Level`):** implementou armazenamento e retorno real de blocos de `64` bytes com política de inserção/substituição segura e latência modelada, comprovando recuperação íntegra dos dados (`errs = 0`), redução da acurácia do observador no limiar DRAM de `100%` para `50%` e o impacto real em `O3CPU` nas cargas sintéticas avaliadas.

## Fontes

- [Relatório e evidências históricas do TP1](../../tp1/resultados/treasure-lru/relatorio.md)
- [Buffer de metadados do TP1](../../tp1/treasure_lru/treasure_lru/treasure_buffer.h)
- [Contabilização de candidatos no TP1](../../tp1/treasure_lru/treasure_lru/treasure_lru.cc)
- [Relatório dos microbenchmarks do TP2](./resultados_microbenchmarks/relatorio_microbenchmarks.md)
- [Relatório PARSEC do TP2](./resultados_parsec/relatorio_parsec.md)
- [Contabilização de candidatos no TP2](../gem5/src/mem/cache/replacement_policies/treasure_lru_rp.cc)
- [Relatório da demonstração funcional em Ruby](./resultados_treasurecache_ruby/relatorio_treasurecache_ruby.md)
- [Relatório consolidado do TP2](./RELATORIO_CONSOLIDADO_TP2.md)

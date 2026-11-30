# Análise exploratória da instrumentação Treasure-LRU no gem5

## 1. Ambiente

- gem5:
- Tag do repositório:
- CPU:
- SO Linux/WSL:
- Cache L1 I:
- Cache L1 D:
- Cache L2/LLC:
- Linha de cache:
- Memória:
- Modo:

## 2. Metodologia

Este arquivo é um modelo para o recorte exploratório executado. Preencha
somente com evidências reais; não acrescente cargas ou resultados que não
foram medidos.

Ambas as políticas foram executadas sobre hardware idêntico. Apenas a política
de substituição da LLC foi alterada. Foram aplicados aquecimento e uma janela
ROI fixa. O recorte contém microbenchmarks e duas cargas PARSEC; SPEC CPU 2017,
prevista na proposta original, foi excluída e deve ser citada como limitação.
Configurações, entradas e hashes estão registrados nas evidências.

## 3. Cargas de trabalho

A tabela descreve as cargas aceitas. Informe os parâmetros efetivamente
utilizados em qualquer nova execução.

| Suíte | Benchmark/perfil | Entrada e variante | Núcleos provisionados | Repetições por política |
|---|---|---|---|---:|
| Microbenchmark | `llc_resident`, `sequential`, `strided`, `controlled_collision` | Matrizes e acessos sintéticos | 2 | 3 |
| PARSEC 3.0 | `x264` | `simsmall`, dois quadros, sem perdas (QP=0) | 4 | 3 |
| PARSEC 3.0 | `freqmine` | `simsmall`, completa, limiar 220 | 4 | 3 |

## 4. Resultados

Incluir os arquivos gerados por `tp2/gem5/analyze_tp2_runs.py`:

- `summary.json`
- `results.csv`
- `results.md`

Não apresente valores neste modelo sem execuções reais.

## 5. Análise

Relacionar cada variação de IPC, taxa de falhas da LLC e tempo simulado com o
perfil da carga de trabalho. Distinguir os contadores instrumentais do
Treasure-LRU de acertos e latências reais. O protótipo atual registra
correspondências no buffer auxiliar, mas não serve dados nem altera o atraso
causado por uma falha de cache.

## 6. Conclusão

Concluir somente depois das comparações pareadas LRU/Treasure-LRU e das
repetições suficientes. Registrar limitações de licença, disponibilidade de
entradas e custo computacional.

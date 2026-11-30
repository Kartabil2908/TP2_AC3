# Análise do Custo de Desempenho em Políticas de Cache Seguras com Treasure-LRU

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

Este arquivo é um modelo. Preencha somente com as execuções reais e ajuste os parâmetros da tabela; as entradas previstas não comprovam testes concluídos.

Ambas as políticas foram executadas sobre hardware idêntico. Apenas a política
de substituição da LLC foi alterada. Foram aplicados aquecimento e uma janela
ROI fixa. Os SPEC CPU 2017, PARSEC 3.0 e o microbenchmark foram configurados
em um manifesto com caminhos, entradas e hashes registrados.

## 3. Cargas de trabalho

A tabela representa o planejamento. Atualize entradas e threads conforme a execução real; os testes PARSEC aceitos solicitaram duas threads de trabalho e provisionaram quatro núcleos.

| Suíte | Benchmark | Perfil | Entradas | Threads |
|---|---|---|---|---:|
| SPEC CPU 2017 | mcf | Uso intensivo de memória | | 1 |
| SPEC CPU 2017 | gcc | Uso intensivo de processamento | | 1 |
| SPEC CPU 2017 | perlbench | Uso intensivo de processamento | | 1 |
| PARSEC 3.0 | x264 | Múltiplas threads e LLC compartilhada | | 4 |
| PARSEC 3.0 | freqmine | Múltiplas threads e LLC compartilhada | | 4 |
| Autoral | matrix_stride | Estresse | | 2 |

## 4. Resultados

Incluir os arquivos gerados por `tp2/gem5/analyze_tp2_runs.py`:

- `summary.json`
- `results.csv`
- `results.md`

Não apresente valores neste modelo sem execuções reais.

## 5. Análise

Relacionar cada variação de IPC, taxa de falhas da LLC e tempo simulado com o perfil
do carga de trabalho. Distinguir os contadores instrumentais do Treasure-LRU de acertos reais
e latência real. O protótipo atual registra correspondências no buffer auxiliar,
mas não serve dados nem altera o atraso causado por uma falha de cache.

## 6. Conclusão

Concluir somente depois das comparações pareadas LRU/Treasure-LRU e das
repetições suficientes. Registrar limitações de licença, disponibilidade de
entradas e custo computacional.

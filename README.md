# Treasure-LRU

Repositório de apoio ao trabalho acadêmico sobre políticas de cache e canais
laterais. A proposta investiga o overhead de uma política inspirada no
TreasureCache, comparando-a com LRU. Os artigos de referência e os documentos
do grupo estão separados das evidências experimentais.

## Contexto e escopo

A proposta inicial descreve uma avaliação no gem5; os artefatos experimentais
presentes aqui são de uma prova de conceito estatística executada no ChampSim.
Eles registram uma política LRU e uma variante chamada Treasure-LRU, mas não
incluem o código-fonte do simulador, as configurações usadas, o trace de entrada
nem os executáveis. Portanto, os resultados arquivados não são reproduzíveis
somente com este repositório.

O experimento disponível **não valida a eficácia de segurança do TreasureCache**:
os contadores `candidate_hits` indicam correspondências no buffer auxiliar, não
hits reais servidos pelo buffer nem mudanças de latência. Os testes isolados
validam operações do buffer, não uma defesa contra um atacante e uma vítima
concorrentes.

## Organização

```text
artigos/                       PDFs dos quatro trabalhos de referência
documentos/                    Proposta, trabalhos e material de apresentação
resultados/treasure-lru/        Relatório, comparação e manifesto dos resultados
  logs/                         Saídas da compilação, testes e simulações
treasure_lru/                    Modelo trace-driven executável em Python
tests/                           Testes unitários do modelo
```

- [Artigos e síntese da literatura](<./artigos/README.md>)
- [Proposta do TP2](<./documentos/AC3___TP2.pdf>)
- [Trabalho prático anterior](<./documentos/Trabalho_Prático_1__Etapa_3___Final_.pdf>)
- [Artigo do TP1 em português](<./documentos/ArtigoTP1_Português.pdf>)
- [Banner do trabalho](<./documentos/Banner AC3.pdf>)
- [Resultados da PoC](<./resultados/treasure-lru/relatorio.md>)
- [Manifesto com métricas e hashes](<./resultados/treasure-lru/evidencias.json>)
- [Comparação em CSV](<./resultados/treasure-lru/comparacao.csv>)
- [Modelo executável e protocolo](<./resultados/treasure-lru/modelo-executavel.md>)
- [Resultados sintéticos do modelo](<./resultados/treasure-lru/modelo.csv>)

## Executar o modelo trace-driven

Requer Python 3.10+ e não depende de pacotes externos:

```powershell
python -m unittest discover -s tests -v
python -m treasure_lru --rounds 20 --output resultados/treasure-lru/modelo.csv
```

O comando gera traces sintéticos `compute`, `memory` e `contention`, compara
LRU com Treasure-LRU e imprime/grava as métricas em CSV. Os parâmetros de
cache, FIFO e latência podem ser ajustados com `--sets`, `--ways`,
`--buffer-capacity`, `--llc-hit-cycles` e `--memory-cycles`.

## Resultados arquivados

| Cenário | LRU | Treasure-LRU | O que se pode concluir |
|---|---:|---:|---|
| Base (`perlbench`, 5 M instruções) | IPC 1,857 | IPC 1,857 | IPC e estatísticas LLC iguais nesta execução |
| Stress (10 mil instruções) | IPC 0,00861 | IPC 0,00861 | Os contadores do buffer foram exercitados; o desempenho não mudou |

O cenário base registrou zero inserções no buffer; no cenário de stress foram
registrados 10.173 inserções e 10.162 `candidate_hits`. Ambos usaram um único
CPU/domínio. Esses números são evidências de instrumentação, não uma medição de
proteção contra ataques nem uma estimativa geral do overhead.

## Lacunas para uma avaliação reproduzível

1. Incluir o código alterado e a revisão exata do ChampSim, além das
   configurações e do script de execução.
2. Disponibilizar a origem do trace ou instruções para obtê-lo, documentando
   hashes e parâmetros de aquecimento e simulação.
3. Executar workloads representativos e cenários concorrentes com domínios de
   segurança distintos.
4. Medir hits e latências efetivamente servidos pelo buffer, comportamento da
   LLC/DRAM e overhead em relação ao baseline.
5. Revisar as alegações dos documentos anteriores: a PoC atual não demonstra
   “falsos hits” reais nem mitigação de ataques.

Os caminhos absolutos de Linux no manifesto descrevem o ambiente original de
execução e não são comandos executáveis neste repositório.

O novo modelo em Python é uma ferramenta didática trace-driven: não é uma
integração com gem5/ChampSim, não modela CPU/O3, coerência, escrita,
prefetching, DRAM ou execução concorrente e não reproduz o SPEC/PARSEC. Suas
latências são parâmetros ilustrativos; os resultados não devem ser apresentados
como IPC, tempo de execução real ou validação de segurança.

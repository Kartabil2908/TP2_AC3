# Testes Treasure-LRU: prova de conceito estatística

Revisão: 410cee62d9c429c043ea611325ce00e6c303be2a

Os logs registram 10 testes isolados do buffer passando na compilação
histórica; eles não validam a correção de domínio adicionada posteriormente.

Este relatório registra uma prova de conceito estatística no ChampSim. Ela não é uma
reprodução da avaliação do artigo TreasureCache nem uma validação de segurança.
Consulte o [guia do repositório](../../README.md) e a
[síntese dos artigos](../../artigos/README.md) para o contexto.

| Cenário | Política | Instruções | Ciclos | IPC | Acertos da LLC | Falhas da LLC | Inserções* | Candidatos* |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| stress | lru | 10000 | 1161426 | 0.00861 | 0 | 9688 | - | - |
| stress | treasure | 10000 | 1161426 | 0.00861 | 0 | 9688 | 10173 | 10162 |
| base | lru | 5000000 | 2692632 | 1.857 | 0 | 848 | - | - |
| base | treasure | 5000000 | 2692632 | 1.857 | 0 | 848 | 0 | 0 |

*Inserções e candidatos incluem aquecimento e simulação.
Os dados detalhados e os hashes estão em
[evidencias.json](./evidencias.json); as saídas originais estão em
[logs/](./logs/).

## Interpretação

O cenário stress histórico exercitou inserções e consultas, mas usou um único
CPU/domínio e não valida a política corrigida de evicções entre domínios. O LRU
efetivo permaneceu igual.
`candidate_hits` são correspondências contabilizadas pela instrumentação; não
significam que um acesso foi servido pelo buffer nem que sua latência foi
alterada. Zero candidatos no trace base é um resultado possível; não comprova
erro nem proteção contra ataques.

## Limitações

- PoC estatística: candidatos não viram acertos efetivos e não alteram latência ou DRAM.
- Os logs e contadores preservados foram gerados antes da correção do filtro
  entre domínios no código-fonte recuperado; não são resultados da versão
  corrigida e devem ser tratados somente como evidência histórica.
- Contadores Treasure incluem aquecimento e simulação; estatísticas CPU/LLC são da fase medida.
- demand_miss_checks conta consultas LOAD/RFO, incluindo novas tentativas sob pressão de filas.
- CPU_ID é um domínio simplificado. Um núcleo não demonstra isolamento entre processos ou resistência a ataques.
- A associação de domínio é o núcleo que preencheu o bloco. Compartilhamento e coerência não são modelados.
- stress usa caches reduzidas para diagnóstico; não representa desempenho da configuração original.

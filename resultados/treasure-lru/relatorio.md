# Testes Treasure-LRU: prova de conceito estatistica

Revisao: 410cee62d9c429c043ea611325ce00e6c303be2a

Os logs registram 10 testes isolados do buffer passando na compilação
histórica; eles não validam a correção de domínio adicionada posteriormente.

Este relatorio registra uma PoC estatistica no ChampSim. Ela nao e uma
reproducao da avaliacao do artigo TreasureCache nem uma validacao de seguranca.
Consulte o [guia do repositorio](../../README.md) e a
[sintese dos artigos](../../artigos/README.md) para o contexto.

| Cenario | Politica | Instrucoes | Ciclos | IPC | LLC hits | LLC misses | Insercoes* | Candidatos* |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| stress | lru | 10000 | 1161426 | 0.00861 | 0 | 9688 | - | - |
| stress | treasure | 10000 | 1161426 | 0.00861 | 0 | 9688 | 10173 | 10162 |
| base | lru | 5000000 | 2692632 | 1.857 | 0 | 848 | - | - |
| base | treasure | 5000000 | 2692632 | 1.857 | 0 | 848 | 0 | 0 |

*Insercoes e candidatos incluem aquecimento e simulacao.
Os dados detalhados e os hashes estao em
[evidencias.json](./evidencias.json); as saidas originais estao em
[logs/](./logs/).

## Interpretacao

O cenario stress histórico exercitou inserções e consultas, mas usou um único
CPU/domínio e não valida a política corrigida de evicções entre domínios. O LRU
efetivo permaneceu igual.
`candidate_hits` sao correspondencias contabilizadas pela instrumentacao; nao
significam que um acesso foi servido pelo buffer nem que sua latencia foi
alterada. Zero candidatos no trace base e um resultado possivel; nao comprova
erro nem protecao contra ataques.

## Limitacoes

- PoC estatistica: candidatos nao viram hits efetivos e nao alteram latencia ou DRAM.
- Os logs e contadores preservados foram gerados antes da correção do filtro
  entre domínios no código-fonte recuperado; não são resultados da versão
  corrigida e devem ser tratados somente como evidência histórica.
- Contadores Treasure incluem warmup e simulacao; estatisticas CPU/LLC sao da fase medida.
- demand_miss_checks conta consultas LOAD/RFO, incluindo novas tentativas sob pressao de filas.
- CPU_ID e um dominio simplificado. Um nucleo nao demonstra isolamento entre processos ou resistencia a ataques.
- A associacao de dominio e o nucleo que preencheu o bloco. Compartilhamento e coerencia nao sao modelados.
- stress usa caches reduzidas para diagnostico; nao representa desempenho da configuracao original.

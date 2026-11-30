# Resultados do TP2

Os dados abaixo são derivados exclusivamente de estatísticas reais do gem5. Nenhum valor foi estimado ou sintetizado.

Cada linha corresponde a uma repetição pareada. N/A indica que a variação percentual tem denominador zero.

As taxas de falhas são proporções entre 0 e 1; multiplique por 100 para obter porcentagens. Os nomes das cargas correspondem aos identificadores dos cenários.

| Suíte | Carga de trabalho | Perfil | Repetição | Núcleos/threads | IPC LRU | IPC Treasure-LRU | Δ IPC % | Taxa de falhas LRU | Taxa de falhas Treasure-LRU | Δ taxa de falhas % | Tempo LRU (s) | Tempo Treasure-LRU (s) | Δ tempo % |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Autoral | llc_resident | Residente na LLC | 1 | 2 | 1.605268 | 1.605268 | 0.00 | 0.000000 | 0.000000 | N/A | 0.000059982 | 0.000059982 | 0.00 |
| Autoral | llc_resident | Residente na LLC | 2 | 2 | 1.605268 | 1.605268 | 0.00 | 0.000000 | 0.000000 | N/A | 0.000059982 | 0.000059982 | 0.00 |
| Autoral | llc_resident | Residente na LLC | 3 | 2 | 1.605268 | 1.605268 | 0.00 | 0.000000 | 0.000000 | N/A | 0.000059982 | 0.000059982 | 0.00 |
| Autoral | sequential | Uso intensivo de memória com acesso sequencial | 1 | 2 | 0.318881 | 0.318881 | 0.00 | 1.000000 | 1.000000 | 0.00 | 0.000376603 | 0.000376603 | 0.00 |
| Autoral | sequential | Uso intensivo de memória com acesso sequencial | 2 | 2 | 0.318881 | 0.318881 | 0.00 | 1.000000 | 1.000000 | 0.00 | 0.000376603 | 0.000376603 | 0.00 |
| Autoral | sequential | Uso intensivo de memória com acesso sequencial | 3 | 2 | 0.318881 | 0.318881 | 0.00 | 1.000000 | 1.000000 | 0.00 | 0.000376603 | 0.000376603 | 0.00 |
| Autoral | strided | Uso intensivo de memória com acesso em saltos | 1 | 2 | 0.337426 | 0.337426 | 0.00 | 1.000000 | 1.000000 | 0.00 | 0.000605898 | 0.000605898 | 0.00 |
| Autoral | strided | Uso intensivo de memória com acesso em saltos | 2 | 2 | 0.337426 | 0.337426 | 0.00 | 1.000000 | 1.000000 | 0.00 | 0.000605898 | 0.000605898 | 0.00 |
| Autoral | strided | Uso intensivo de memória com acesso em saltos | 3 | 2 | 0.337426 | 0.337426 | 0.00 | 1.000000 | 1.000000 | 0.00 | 0.000605898 | 0.000605898 | 0.00 |
| Autoral | controlled_collision | Conflito físico controlado em um conjunto da LLC | 1 | 2 | 1.101314 | 1.101314 | 0.00 | 0.596942 | 0.596942 | 0.00 | 0.000136343 | 0.000136343 | 0.00 |
| Autoral | controlled_collision | Conflito físico controlado em um conjunto da LLC | 2 | 2 | 1.101314 | 1.101314 | 0.00 | 0.596942 | 0.596942 | 0.00 | 0.000136343 | 0.000136343 | 0.00 |
| Autoral | controlled_collision | Conflito físico controlado em um conjunto da LLC | 3 | 2 | 1.101314 | 1.101314 | 0.00 | 0.596942 | 0.596942 | 0.00 | 0.000136343 | 0.000136343 | 0.00 |

# Modelo trace-driven executável

Este repositório agora inclui um modelo independente para exercitar LRU e uma
variante com Treasure Buffer FIFO em traces sintéticos. Ele torna verificáveis
as operações básicas da política, mas **não** é o experimento em gem5 solicitado
pela proposta e não substitui sua implementação/instrumentação no simulador.

## Modelo

- LLC set-associativa, com LRU por conjunto; cada linha guarda o domínio que a
  inseriu.
- Buffer auxiliar totalmente associativo, com capacidade configurável e FIFO.
- Uma vítima só entra no buffer quando o domínio que a expulsou difere do
  domínio que inseriu a linha.
- Uma consulta ao buffer só é candidata quando endereço de linha e domínio
  coincidem. Consulta não altera a ordem FIFO.
- Hit na LLC e candidato do buffer custam `llc-hit-cycles`; miss servido da
  memória custa `memory-cycles`. Esses valores são parâmetros artificiais e os
  acessos são serializados.
- Os traces não têm escrita; portanto, coerência, atualização de dados e
  compartilhamento real entre processos não são modelados.

## Reproduzir

Com Python 3.10 ou superior, sem dependências de terceiros:

```powershell
python -m unittest discover -s tests -v
python -m treasure_lru --rounds 20 --output resultados\treasure-lru\modelo.csv
```

Os três padrões gerados cobrem um conjunto pequeno e reutilizado (`compute`),
um fluxo de um único domínio maior que a LLC (`memory`) e expulsões alternadas
entre dois domínios (`contention`). Os valores padrão são 8 conjuntos, 4 vias,
linhas de 64 bytes, buffer com 16 entradas, 12 ciclos para LLC e 180 ciclos
para memória.

O arquivo [modelo.csv](./modelo.csv) foi gerado com 20 rounds para servir de
exemplo reproduzível. No cenário de contenção, o buffer atendeu 160 dos 960
acessos; isso reduziu as falhas de memória modeladas de 960 para 800 e os ciclos
artificiais de 172.800 para 145.920. O conjunto pequeno teve resultados iguais
nas duas políticas e o fluxo de memória, por usar apenas um domínio, não gerou
evicções cruzadas. Esses números descrevem somente os traces e as latências
artificiais deste modelo.

## Interpretar as métricas

- `llc_misses` inclui consultas que foram servidas pelo Treasure Buffer;
  `memory_misses` conta apenas as que precisaram da memória.
- `candidate_hits` mede atendimento pelo buffer no modelo, não um ataque
  neutralizado nem uma medição de latência de hardware.
- `modeled_cycles` é a soma das latências constantes por requisição. Não é
  tempo total de execução de um programa, IPC nem estimativa calibrada de
  desempenho.
- As comparações legadas em `comparacao.csv` vêm de logs de ChampSim; o CSV
  gerado pelo modelo Python é outra experiência e deve permanecer separado.

## Trabalho ainda necessário para o TP2

Para responder à pergunta experimental do documento principal, o grupo ainda
precisa integrar a política ao gem5, fixar e registrar a revisão/configuração,
executar SPEC CPU 2017 e PARSEC 3.0 com ROI e warm-up iguais entre políticas,
medir estatísticas de CPU/LLC e validar o atendimento funcional/coerente do
buffer. O código e os dados dessas suítes não estão neste repositório; nenhum
resultado de gem5 ou benefício de segurança é alegado aqui.

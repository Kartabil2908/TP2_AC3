# Módulo Treasure-LRU para ChampSim

Esta pasta contém um módulo de política de substituição para ChampSim,
destinado à revisão `410cee62d9c429c043ea611325ce00e6c303be2a`, registrada
em `../resultados/treasure-lru/evidencias.json`.

## Integração com o ChampSim

Copie a pasta `treasure_lru/treasure_lru/` deste módulo do TP1 para a pasta
`replacement/` da cópia do ChampSim. Os arquivos devem ficar em
`replacement/treasure_lru/`. Selecione `treasure_lru` como política de
substituição na configuração da cache e compile conforme o procedimento
do ChampSim para a revisão indicada.

Por exemplo, salve o conteúdo abaixo como `treasure_config.json` na pasta
do ChampSim:

```json
{
  "LLC": {
    "replacement": "treasure_lru"
  }
}
```

Em Linux ou WSL, execute `./config.sh treasure_config.json` e depois `make`,
conforme o guia do ChampSim. O executável aceita os argumentos usuais
`--warmup-instructions`, `--simulation-instructions` e o arquivo de registro
de acessos previamente coletado, chamado trace.

O módulo mantém a substituição LRU e registra o núcleo que preencheu a linha
como um identificador simplificado de domínio. Em uma evicção válida entre
domínios, coloca o endereço do bloco removido e o identificador do proprietário
em um buffer FIFO de 16 entradas. Uma correspondência posterior do mesmo
domínio incrementa `candidate_hit`; **não** é retornada como acerto de cache
nem altera a latência, as requisições de memória ou a execução do programa.
Esses contadores representam instrumentação, não evidência de mitigação
de ataques de canal lateral.

O buffer é uma estrutura auxiliar de acompanhamento: um novo preenchimento
remove cópias correspondentes, e a consulta não altera a ordem FIFO.
Os domínios são índices de núcleos, não identificadores de processos do
sistema operacional. Compartilhamento de dados, coerência e fornecimento
efetivo de dados pelo buffer não são modelados.

## Execução dos testes isolados do buffer

No Windows, com `g++` ou `clang++` disponível em `PATH`:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\tp1\tests\run_treasure_buffer_tests.ps1
```

Os testes compilam o mesmo cabeçalho do buffer usado pelo módulo. Não compilam
o módulo completo, que exige o código do ChampSim na revisão indicada e suas
dependências. Este módulo é destinado ao ChampSim. Uma versão para gem5 exige
implementação própria nas interfaces de cache e substituição do gem5.

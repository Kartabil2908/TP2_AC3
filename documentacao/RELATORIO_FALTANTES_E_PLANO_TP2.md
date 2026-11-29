# Relatório de Estado e Plano para Conclusão do TP2

## 1. Objetivo

Este relatório descreve o que já foi preparado no repositório, o que ainda
impede a conclusão do Trabalho Prático 2 e o plano para realizar a avaliação
experimental proposta.

O TP2 pretende comparar o Treasure-LRU com o LRU tradicional no gem5,
mantendo constantes a arquitetura, a hierarquia de cache e os workloads. As
métricas principais são IPC, taxa de misses da LLC e tempo simulado.

## 2. Estado atual

### 2.1. Organização e documentação

Foram mantidos no repositório os artigos base, os documentos da disciplina e
as evidências existentes dos trabalhos anteriores.

Também existem:

- documentação dos resultados históricos do Treasure-LRU;
- identificação de que os logs históricos não validam a revisão corrigida;
- proposta do TP2 em PDF;
- checklist de execução;
- template do relatório final.

### 2.2. Implementação local

Foi recuperado e corrigido o módulo Treasure-LRU para ChampSim. O buffer passou
a não aceitar como inserção evicções ocorridas no mesmo domínio.

O repositório também contém:

- microbenchmark C `matrix_stride`;
- testes automáticos do buffer Treasure;
- testes do microbenchmark;
- testes do parsing e das métricas do runner gem5;
- overlay experimental para o gem5 v24.1.0.3;
- script de aplicação do overlay;
- configuração de execução com dois O3CPU;
- L1 privadas em ambos os núcleos;
- L2 compartilhada como LLC;
- modo Syscall Emulation;
- runner para o microbenchmark;
- runner para SPEC CPU 2017, PARSEC 3.0 e microbenchmarks;
- agregador de resultados em JSON, CSV e Markdown;
- manifesto de exemplo dos workloads;
- script de preparação do ambiente gem5 no WSL;
- instruções de compilação e execução.

Os testes locais foram executados com sucesso. Também foi validada a aplicação
do overlay em um checkout limpo da tag oficial `v24.1.0.3`.

### 2.3. Limitação do protótipo atual

A implementação atual registra:

- evicções cruzadas;
- evicções do mesmo domínio;
- inserções no buffer;
- sobrescritas FIFO;
- correspondências de endereço em misses.

Esse protótipo não implementa uma bufferização funcional que sirva dados ao
processador. Portanto, os contadores não devem ser apresentados como hits reais,
mitigação comprovada ou medicão real de latência. Eles validam apenas a
instrumentação e a operação lógica do buffer.

## 3. O que falta

### 3.1. Ambiente de execução

É necessário habilitar a virtualização na BIOS/UEFI da máquina e instalar uma
distribuição Linux no WSL. O WSL2 depende dos componentes de Plataforma da
Máquina Virtual e Virtualização baseada em Segurança do Windows.

Depois da instalação:

- devem ser instaladas as dependências do gem5;
- o gem5 v24.1.0.3 deve ser compilado no Linux;
- o microbenchmark C deve ser compilado para Linux x86-64.

### 3.2. Workloads externos

Os seguintes workloads externos não estão no repositório:

| Suíte | Workloads |
|---|---|
| SPEC CPU 2017 | mcf, gcc, perlbench |
| PARSEC 3.0 | x264, freqmine |

O SPEC CPU 2017 requer distribuição/licença adequada. PARSEC 3.0 precisa ser
obtido e compilado separadamente. Os binaries, conjuntos de entrada, licenças
e scripts não devem ser inventados ou redistribuídos sem autorização.

Um manifesto real deve substituir o arquivo de exemplo e registrar:

- executável;
- argumentos;
- conjunto de entrada;
- número de threads;
- quantidade de instruções aquecidas;
- região de interesse;
- hashes dos arquivos.

### 3.3. Medições reais

Ainda faltam execuções pareadas no gem5:

1. LRU como linha de base;
2. Treasure-LRU com configuração idêntica;
3. aquecimento da cache;
4. reset dos contadores;
5. execução da ROI por quantidade fixa de instruções;
6. repetição dos experimentos;
7. coleta de IPC, misses da LLC e tempo simulado.

Os resultados devem ser extraídos dos arquivos `stats.txt` reais. O agregador
existente calcula a variação percentual pela fórmula:

```text
(Treasure-LRU - LRU) / LRU × 100
```

### 3.4. Implementação funcional da proteção

Para uma avaliação arquitetural completa, o protótipo deve evoluir além da
contabilização:

- armazenar bloco ou dados da linha evadida;
- distinguir domínio proprietário e domínio demandante;
- integrar o buffer ao fluxo real de miss e hit da LLC;
- definir latência de acesso ao buffer;
- retornar dados somente na semântica prevista pelo TreasureCache;
- invalidar entradas após acesso, substituição ou sobrescrição;
- medir o impacto real em ciclos, IPC e misses;
- comparar os contadores com a alteração observada no desempenho.

Até esse ponto, os testes devem continuar confirmando que o código não altera
o funcionamento da cache fora do comportamento instrumentado.

### 3.5. Relatório final

Após as execuções reais, será necessário:

- preencher o ambiente de hardware simulado;
- registrar versões e hashes;
- documentar inputs e parâmetros;
- apresentar tabelas por benchmark;
- gerar gráficos comparativos;
- calcular médias e variações;
- explicar diferenças por perfil memory-intensive ou compute-intensive;
- discutir contencão entre núcleos;
- registrar limitações metodológicas;
- concluir se o Treasure-LRU apresentou custo aceitável ou significativo.

## 4. Plano de conclusão

### Etapa 1 - Preparar o ambiente

1. Ativar virtualização na BIOS/UEFI.
2. Instalar Ubuntu no WSL2.
3. Executar `gem5/setup_gem5_wsl.sh`.
4. Confirmar o compilador `build/X86/gem5.opt`.

### Etapa 2 - Validar o microbenchmark

1. Compilar `benchmarks/matrix_stride`.
2. Executar o runner matrix/stride com LRU.
3. Executar o mesmo workload com Treasure-LRU.
4. Confirmar estatísticas reais de IPC e misses da LLC.
5. Comparar os resultados pela variação percentual.

### Etapa 3 - Preparar workloads externos

1. Disponibilizar uma instalação autorizada do SPEC CPU 2017.
2. Compilar/obter os bins e inputs de `mcf`, `gcc` e `perlbench`.
3. Compilar/obter os bins e inputs de `x264` e `freqmine`.
4. Preencher um manifesto real com hashes e parâmetros.
5. Verificar todos os executáveis antes de iniciar simulações longas.

### Etapa 4 - Executar os experimentos

1. Executar cada workload com LRU.
2. Executar a mesma workload com Treasure-LRU.
3. Usar a mesma arquitetura, aquecimento e ROI.
4. Executar repetições suficientes para observar estabilidade.
5. Salvar `stats.txt`, logs de comando e hashes.

### Etapa 5 - Agregar e analisar

1. Executar `gem5/analyze_tp2_runs.py`.
2. Conferir `summary.json`, `results.csv` e `results.md`.
3. Gerar gráficos de IPC, misses da LLC e tempo.
4. Relacionar os resultados com o tipo de workload.
5. Revisar os dados para impedir que contadores instrumentais sejam
   interpretados como resultados de segurança.

### Etapa 6 - Concluir o relatório

1. Preencher `documentacao/TP2_RELATORIO_TEMPLATE.md`.
2. Inserir tabelas e gráficos reais.
3. Registrar limitações do SPEC/PARSEC e da instrumentação.
4. Comparar a hipótese original com os dados obtidos.
5. Apresentar uma conclusão baseada apenas em resultados reproduzidos.

## 5. Critérios de conclusão

O TP2 estará terminado quando:

- o gem5 estiver compilado e registrado em versão fixa;
- todos os workloads planejados tiverem sido executados;
- existirem pares LRU/Treasure-LRU com a mesma configuração;
- os aquecimentos e ROIs estiverem documentados;
- o IPC, os misses da LLC e o tempo estiverem medidos;
- houver repetições e variação percentual calculada;
- os resultados puderem ser reproduzidos pelos arquivos do repositório;
- o buffer tiver semântica funcional ou a avaliação tiver sido claramente
  limitada a uma PoC de instrumentação;
- o relatório final apresentar metodologia, resultados e conclusão.

## 6. Situação atual

O repositório já contém a infraestrutura local necessária para:

- testes;
- integração experimental;
- execução dos workloads;
- coleta e agregação dos dados;
- documentação da reprodução.

O item que ainda bloqueia a conclusão é o ambiente externo de execução:
virtualização no Windows, Linux/WSL, compilação do gem5 e obtenção dos
workloads licenciados. Uma vez disponíveis, o repositório possui os scripts
necessários para avançar da preparação para as medições reais.

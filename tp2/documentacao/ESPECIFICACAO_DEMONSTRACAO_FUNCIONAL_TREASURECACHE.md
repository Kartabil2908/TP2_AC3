# Especificação de handoff: demonstração funcional do TreasureCache

## Objetivo

Construir uma prova de conceito em gem5 que demonstre, em um cenário
controlado, que uma linha de cache evictada pode ser preservada no buffer,
retornada corretamente em uma falta posterior e tornar a observação da
evicção menos distinguível para outro domínio. A demonstração deve separar:

1. **Funcionalidade:** o buffer realmente armazena e devolve os dados.
2. **Temporização:** o caminho de buffer tem a latência definida pelo desenho.
3. **Mitigação:** o observador perde capacidade de distinguir o evento no
   cenário medido.
4. **Custo:** o overhead de desempenho é medido separadamente.

Esta especificação não afirma que esses resultados já existam. É um handoff
para implementar e validar a extensão; os 36 resultados existentes continuam
sendo evidência da instrumentação não funcional.

## Diagnóstico do estado atual

- **TP1:** a PoC ChampSim mantém LRU e guarda endereço de bloco/domínio no
  buffer. O `candidate_hits` é incrementado por uma correspondência de tag;
  não representa dados devolvidos. As evidências preservadas registram que os
  logs são históricos, anteriores à correção de evicções entre domínios.
- **TP2:** a política gem5 atual usa `ClassicCache` e conserva a seleção LRU.
  `TreasureBuffer` guarda bloco, domínio e validade, sem payload de linha.
  `notifyMiss` consulta tags e incrementa contadores, mas não responde à falta
  nem altera a latência. O `controlled_collision` atual exercita contadores;
  não comprova recuperação de dados nem redução de vazamento.
- A igualdade de IPC/ciclos no TP1 e das métricas LRU/Treasure-LRU no TP2 é
  válida apenas para as execuções reportadas. Não mede o overhead de um buffer
  funcional.
- A apresentação do TP1 descreve os 10.162 candidatos do cenário `stress`
  como hits e conclui mitigação efetiva. Essa conclusão não é sustentada pelo
  código nem pelos logs históricos. O relatório comparativo explica a
  diferença entre correspondência de tag e hit servido.

## Arquivos relevantes

- `tp2/gem5/src/mem/cache/replacement_policies/treasure_buffer.hh`:
  atualmente é apenas metadado; não armazena bytes da linha.
- `tp2/gem5/src/mem/cache/replacement_policies/treasure_lru_rp.cc`:
  instrumenta domínio, evicções e consultas de tags no caminho ClassicCache.
- `tp2/gem5/apply_gem5_overlay.py`: overlay atualmente fixado ao gem5
  v24.1.0.3; seus pontos de extensão são de substituição/cache Classic.
- `tp2/gem5/se_collision_roi.py` e
  `tp2/benchmarks/domain_collision.c`: cenário sintético existente de
  colisões físicas entre dois núcleos. Pode servir de referência para o
  harness, mas não é um teste funcional do buffer.
- `tp2/documentacao/resultados_microbenchmarks/relatorio_microbenchmarks.md`
  e `tp2/documentacao/resultados_parsec/relatorio_parsec.md`: resultados
  exploratórios já existentes; não precisam ser repetidos para esta tarefa.
- `tp1/resultados/treasure-lru/relatorio.md` e `evidencias.json`: evidências
  históricas do TP1, com limitações descritas.
- Artigo de referência:
  `artigos/TreasureCache_Hiding_Cache_Evictions_Against_Side_Channel_Attacks.pdf`.

## Direção arquitetural

Uma política de substituição ClassicCache consegue manter metadados e escolher
vítimas, mas não é o ponto apropriado para fornecer payload de uma falta. A
implementação funcional precisa estar no caminho que controla dados,
respostas e coerência.

O artigo de referência descreve uma implementação gem5 integrada ao controlador
de cache/coerência. A implementação do artigo usa gem5 Ruby, MESI e uma
hierarquia de três níveis; o controlador LLC também gerencia o buffer. O artigo
modifica o back-invalidation para que caches privadas respondam com
`ACK_EXIST`/`ACK_NOTEXIST`, permitindo ao LLC obter informação de sharers sem
atraso adicional no fluxo avaliado.

No gem5 v24.1.0.3 disponível para o projeto, `MESI_Three_Level` instancia
controladores L0/L1 por CPU e controladores L2 por cluster. O protocolo inclui
o controlador de cache compartilhada de `MESI_Two_Level-L2cache.sm`, que
declara eventos de substituição limpa e suja e envia respostas/dados. Esse é
um candidato concreto para a extensão, mas não se deve presumir que corresponda
exatamente à implementação do artigo: mapear os estados, mensagens e
back-invalidations antes de editar. Não assumir que um buffer FIFO de tags
equivale ao desenho publicado; justificar qualquer alternativa a Ruby.

### Elementos do desenho publicado a preservar

O artigo descreve um buffer totalmente associativo com mapeamento de endereço
físico para índice, armazenamento dos dados da linha e metadados seguros. A
busca localiza a entrada e recupera seus dados; o controlador LLC pode então
enviar esses dados à hierarquia. A estimativa do artigo é de dois ciclos: um
para buscar o endereço na CAM e outro para ler os dados. O alvo é uma latência
comparável à da LLC. A configuração gem5 da prova de conceito deve modelar e
registrar esses tempos, não presumir que eles aparecem automaticamente ao
acrescentar uma classe de buffer.

A política não armazena indiscriminadamente toda evicção. O artigo considera
explorável, por exemplo, uma linha evictada que ainda tenha cópias em caches
privadas ou uma linha substituída durante a recarga de um bloco vindo do
buffer. O controlador usa informação de evictor e sharers: para evicções por
substituição, o artigo obtém informação precisa durante a back-invalidation;
para `flush`, descreve consultas conservadoras às caches privadas.

Para impedir que um domínio atacante expulse unilateralmente linhas protegidas
do buffer, o desenho mantém `security_domain_list` por entrada, um contador de
blocos possuídos por núcleo/domínio e um `global_threshold`. Uma linha só pode
ser substituída quando não tem domínios proprietários; a política de
propriedade invalida estados segundo as regras do artigo. O handoff não fixa
valores de limiar ou simplifica essas regras: eles devem ser extraídos da
configuração experimental escolhida e documentados.

As regras de linhas sujas e cópias existentes no buffer são críticas à
correção. A seção de consistência do artigo descreve writeback para manter
memória e cópias bufferizadas coerentes; a implementação deve reproduzir o
protocolo exato e testar sobrescrita por dados mais novos, sem descartar dados
modificados. Os detalhes estão nas seções V-C, V-D, V-E, VI e VII-B do artigo.
A seção VI descreve a implementação Ruby/MESI e a alteração de
back-invalidation; a VII-B mede latências de LLC-hit, buffer-hit e buffer-miss
em vez de inferi-las de IPC.

Se uma implementação reduzida cobrir apenas linhas limpas, leituras ou um
único protocolo de compartilhamento, restringir formalmente o escopo do teste
e não apresentar o resultado como validação geral da defesa.

## Requisitos funcionais

1. Capturar o **conteúdo completo** da linha evictada junto com endereço,
   domínio proprietário e estado necessário à consistência.
2. Em uma falta elegível, localizar a linha no buffer e devolver os bytes
   corretos ao requisitante. A atualização não pode ser apenas um contador.
3. Definir o que acontece com linhas sujas, sharers, invalidações, refills,
   duplicatas, sobrescritas, conflitos e linhas sem domínio reconhecido.
   Nenhum caso deve descartar silenciosamente dados modificados.
4. Distinguir explicitamente `tag_match`, `buffer_data_hit`,
   `buffer_data_return` e `memory_access` nos contadores e logs.
5. Modelar a latência do caminho de buffer conforme o artigo. Registrar os
   ticks/latência de hit na LLC, hit no buffer e acesso à memória; não inferir
   latência a partir de IPC agregado.
6. Preservar dados e coerência em leituras e escritas dentro do escopo
   implementado.
7. Manter a política LRU de referência inalterada e compará-la com a política
   protegida usando a mesma arquitetura, entradas e janela.

## Testes e critérios de aceitação

### A. Correção dos dados

- Inicializar linhas com padrões conhecidos, causar uma evicção controlada e
  ler novamente a linha pelo caminho do buffer.
- Comparar todos os bytes ou checksum do valor devolvido com a referência.
- Cobrir hit e miss no buffer, domínio elegível/não elegível, sobrescrita e
  operações de escrita que estejam no escopo.
- Validar que as estatísticas distinguem hits de tags de hits que realmente
  devolveram dados.

### B. Temporização

- Medir separadamente uma linha presente na LLC, uma servida pelo buffer e uma
  obtida da memória.
- Conferir que o buffer segue a latência especificada e que os ticks relatados
  correspondem ao caminho realmente usado.
- Registrar configuração, protocolo, latências e ROI.

### C. Demonstração de mitigação

- Usar somente workloads sintéticos locais no gem5, com dois domínios de CPU
  identificados explicitamente: um produz acessos à linha monitorada e o
  outro exerce pressão controlada sobre a LLC.
- Comparar a configuração LRU de referência com a configuração protegida em
  pares equivalentes. Incluir controles sem conflito e com atividade no mesmo
  domínio.
- Medir se um observador consegue distinguir a atividade/evento da vítima
  através do sinal definido no artigo. Escolher previamente uma métrica
  apropriada, por exemplo taxa de classificação ou erro de inferência; não
  declarar mitigação apenas por `candidate_hits`, IPC igual ou contagem de
  evicções.
- Repetir execuções com entradas/condições documentadas e preservar logs,
  estatísticas, configuração, versão e hashes.
- Limitar a conclusão ao protocolo, carga, domínio e parâmetros testados.
  Não executar ataques contra máquinas ou serviços reais.

### D. Custo

Reportar separadamente IPC, ciclos/tempo da ROI, falhas e acessos à LLC,
acessos ao buffer, acessos à memória, ocupação/sobrescritas e custo de
coerência. Uma variação zero de IPC não prova custo zero para outra
implementação, configuração ou workload.

## Sequência recomendada para o agente executor

1. Ler o artigo de TreasureCache e registrar o protocolo Ruby, fluxo de
   mensagens, estados de coerência e temporizações necessários.
2. Inspecionar gem5 v24.1.0.3, começando por `MESI_Three_Level` e seu
   controlador compartilhado, e confirmar compatibilidade com os mecanismos
   do artigo; não editar o simulador até mapear os pontos de
   alocação/evicção, back-invalidation e resposta.
3. Escrever um teste mínimo de ida e volta de uma linha, incluindo conteúdo
   verificável, antes de integrar a carga de dois domínios.
4. Implementar a captura e o retorno de dados com estados/coerência corretos;
   compilar gem5 e executar os testes funcionais.
5. Construir o experimento pareado LRU/protegido e validar os sinais de
   latência e de inferência nos controles definidos.
6. Preservar os resultados exploratórios TP1/TP2 existentes. Não sobrescrever
   relatórios nem converter os antigos `candidate_hits` em hits funcionais.
7. Atualizar o relatório apenas depois de testes e medições passarem; descrever
   limitações e não alegar uma prova universal de segurança.

## Ambiente e estado de trabalho

- WSL2 com Ubuntu 24.04 foi instalado e inicializado para executar gem5.
- As dependências de compilação do gem5 foram instaladas nessa distribuição.
- Ainda não há resultado funcional nem medição de mitigação desta tarefa.
- O repositório contém alterações locais não commitadas relacionadas à remoção
  dos arquivos SPEC e ao relatório comparativo TP1–TP2. Um agente executor
  deve preservá-las e não usar `git reset`, `git clean` ou restaurações amplas.
- SPEC não faz parte deste plano. O objetivo é uma demonstração controlada
  usando workloads sintéticos e, se necessário, as cargas PARSEC já existentes.

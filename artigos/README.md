# Leituras de referência

Os quatro artigos ajudam a separar três questões: se ataques a cache continuam
viáveis, quais mecanismos de defesa são propostos e como cada defesa deve ser
avaliada. Os resumos abaixo são paráfrases para orientar a leitura; os PDFs
originais estão nesta pasta.

## 1. TreasureCache — mecanismo de referência

**Mengming Li, Kai Bu, Chenlu Miao e Kui Ren.** “TreasureCache: Hiding Cache
Evictions Against Side-Channel Attacks.” *IEEE Transactions on Dependable and
Secure Computing*, 21(5), 2024.

[Abrir PDF](<./TreasureCache_Hiding_Cache_Evictions_Against_Side_Channel_Attacks.pdf>)

Em vez de impedir todas as evicções da LLC, o TreasureCache conserva evicções
exploráveis em um buffer auxiliar pequeno e especializado. Uma consulta
posterior pode ser atendida pelo buffer com latência próxima à de um acerto na LLC,
reduzindo a diferença temporal que o atacante tentaria observar. A proposta
também usa informação de compartilhamento/evictor e políticas de inserção e
substituição seguras para administrar o buffer.

**Relação com o projeto:** é a referência direta para a ideia do buffer. A
implementação e a avaliação do artigo são mais completas do que os contadores
estatísticos encontrados neste repositório; os dois resultados não devem ser
tratados como equivalentes.

## 2. Isolamento brando dinâmico e evicção restrita com DSI-RE

**Chuan Lu, Senlin Luo e Limin Pan.** “Dynamic soft isolation and restricted
eviction for cache side channel attack defense.” *Computers & Security*, 161,
104753, 2026.

[Abrir PDF](<./Dynamic soft isolation and restricted eviction for cache side channel.pdf>)

O artigo propõe rótulos de domínio e fronteiras de isolamento ajustáveis
dinamicamente, combinados com restrições de substituição que consideram a
intenção/comportamento observado. A motivação é evitar partições rígidas que
desperdicem capacidade ou não acomodem todos os processos protegidos. Os autores
relatam custo adicional de desempenho inferior a 0,5% nos experimentos deles.

**Relação com o projeto:** fornece contexto para isolamento e restrição de
evicções, mas é uma política distinta do buffer de evicções do TreasureCache.
Os resultados quantitativos do artigo não são resultados desta PoC.

## 3. Ataques LLC em nuvem pública

**Zirui Neil Zhao, Adam Morrison, Christopher W. Fletcher e Josep Torrellas.**
“Last-Level Cache Side-Channel Attacks Are Feasible in the Modern Public
Cloud.” *ASPLOS*, 2024.

[Abrir PDF](<./Last-Level Cache Side-Channel Attacks Are Feasible.pdf>)

O trabalho demonstra um ataque Prime+Probe entre locatários em um ambiente
FaaS público, apesar do ruído e da curta janela de execução. Entre as técnicas
apresentadas estão filtragem e poda de endereços para construir conjuntos de
evicção, sondagem paralela e análise espectral para identificar o conjunto da
vítima.

**Relação com o projeto:** justifica avaliar ameaças realistas e cargas de trabalho
concorrentes; uma simulação com um núcleo isolada não reproduz o cenário do
artigo.

## 4. GhostCache — ataque sem temporizador/contador

**Yu Jin et al.** “GhostCache: Timer- and Counter-Free Cache Attacks Exploiting
Weak Coherence in RISC-V and ARM Chips.” *ACM CCS*, 2025.

[Abrir PDF](<./GhostCache_ Timer-_and Counter_Free Cache Attacks Exploiting.pdf>)

O GhostCache explora a coerência fraca entre caches de instruções e de dados em
alguns chips ARM e RISC-V. Primitivas como Modify+Recall observam efeitos de
invalidação e execução de instruções obsoletas, evitando depender de
temporizadores de alta resolução ou contadores de desempenho.

**Relação com o projeto:** amplia o modelo de ameaça: restringir um canal de
temporização não elimina necessariamente canais laterais baseados em outros
efeitos microarquiteturais. O artigo não avalia o Treasure-LRU deste repositório.

## Síntese para orientar o trabalho

- **TreasureCache** inspira o mecanismo de armazenar evicções exploráveis.
- **DSI-RE** é uma alternativa de isolamento dinâmico e substituição restrita;
  não se deve fundir os dois modelos sem definir claramente a contribuição.
- **Last-Level Cache...** mostra por que ruído, concorrência e contexto de
  execução precisam fazer parte da avaliação de segurança.
- **GhostCache** mostra que o atacante pode não depender de temporização
  convencional; uma defesa deve declarar precisamente quais canais cobre.

Assim, a comparação LRU/Treasure-LRU pode investigar custo de desempenho, mas
uma alegação de segurança exige cenários de ataque e medições funcionais do
buffer, além dos contadores atuais.

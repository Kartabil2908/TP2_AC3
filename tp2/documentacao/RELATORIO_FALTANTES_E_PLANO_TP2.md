# Estado do TP2 e próximos passos

Atualização de 29/11/2026, baseada nas execuções e arquivos brutos preservados.

## Concluído

- Ubuntu 24.04 no WSL2 operacional, com compiladores, Python e SCons.
- gem5 fixado em v24.1.0.3 e compilado com o conjunto de alterações de integração de instrumentação Treasure-LRU.
- 24 simulações aceitas de microbenchmarks: três perfis de matriz e um diagnóstico de colisão, três repetições, duas políticas.
- PARSEC obtido, com fonte e entradas fixadas por versão e SHA-256; x264 e freqmine compilados para Linux.
- Validação nativa e validação funcional completa dos comandos PARSEC configurados no gem5.
- 12 medições PARSEC aceitas: dois programas, três repetições e duas políticas, com auditoria dos seis pares.
- 43 testes Python aprovados, além do teste de integração de threads com TLS, memória compartilhada, barreira e espera pelo término das threads.
- Tabelas, gráficos, estatísticas originais, configurações e instruções de reprodução.

## O que foi medido

Os microbenchmarks anteriores usam dois núcleos O3, L1 privadas e L2 compartilhada. Os detalhes e as contagens originais estão no [relatório dos microbenchmarks](resultados_microbenchmarks/relatorio_microbenchmarks.md).

A etapa PARSEC usa quatro núcleos provisionados, duas threads de trabalho solicitadas, 2 GHz, L1I 32 KiB/L1D 64 KiB por núcleo e L2 compartilhada de 2 MiB/16 vias. Há um processo compartilhado com threads reais, em vez de cópias independentes do aplicativo.

- **freqmine:** simsmall completo, `kosarak_250k.dat`, limiar 220. As 18 contagens finais coincidiram com a referência nativa.
- **x264:** os dois primeiros quadros 640×360 de simsmall, em modo sem perdas, QP=0. Os quadros decodificados no Linux e no gem5 coincidiram exatamente com os pixels de entrada. Essa variante é explícita; não representa a configuração-padrão com perdas do PARSEC.

Os arquivos H.264 podem ter bytes diferentes e representar os mesmos pixels. A validação do modo sem perdas exige igualdade exata dos quadros decodificados contra a entrada, sem tolerância. A tentativa inicial QP=20 apresentou pixels diferentes entre Linux e gem5 e foi excluída dos resultados finais.

Na medição há preparação Atomic e aquecimento O3 antes da reinicialização dos contadores. No x264 aguarda-se atividade da segunda thread de trabalho antes da troca para O3. A janela mede 300 mil instruções no núcleo 1 após 100 mil instruções de aquecimento O3; as contagens reais de todos os núcleos são registradas. O tempo da tabela corresponde à janela, não à aplicação inteira.

Consulte o [relatório PARSEC](resultados_parsec/relatorio_parsec.md), as [instruções de reprodução](../parsec/README.md) e o [lista de verificação](TP2_CHECKLIST.md).

## Evidências e código

- Resultados brutos dos microbenchmarks: `tp2/resultados/tp2-microbenchmarks-20261129/`.
- Resultados brutos PARSEC aceitos: `tp2/resultados/parsec-domains-20261129/`.
- Relatórios, tabelas e figuras para leitura: `tp2/documentacao/resultados_microbenchmarks/` e `tp2/documentacao/resultados_parsec/`.
- Código de preparação/validação PARSEC: `tp2/parsec/`.
- Configuração e script de execução PARSEC: `tp2/gem5/se_parsec_roi.py` e `run_tp2_parsec.py`.
- Alterações de integração: `tp2/gem5/apply_gem5_overlay.py` e `tp2/gem5/src/mem/cache/replacement_policies/`.

Os dados brutos são excluídos do Git e também estão no pacote de evidências entregue à parte. Não misture pilotos descartados com as tabelas aceitas.

O gem5 anterior dos microbenchmarks foi preservado como `build/X86/gem5.opt.microbench-20261129`. A compilação PARSEC inclui duas correções do modo SE: preservar o processo clonado ao trocar de CPU e resolver as filas futex para o contexto ativo. Os hashes dos simuladores de validação e de medição estão separados; a validação freqmine usa a versão preservada e a validação x264 usa a recompilação.

A coleta aceita também preserva os domínios através de aliases, por exemplo `cpu0|switch_cpus0`. Linhas carregadas durante o avanço rápido mantêm o núcleo proprietário após a troca. A versão anterior à correção foi preservada em `build/X86/gem5.opt.parsec-pre-alias`; seus contadores PARSEC não integram as tabelas finais.

## O que ainda falta

1. **SPEC CPU 2017:** obter acesso autorizado e preparar mcf/gcc/perlbench com argumentos e entradas válidos. Foi implementado um runner pareado dedicado, com janelas O3 fixas, hashes e isolamento dos arquivos de entrada em `tp2/gem5/run_tp2_spec.py`; ele ainda não foi executado porque esta branch não contém binaries nem entradas licenciadas. A execução e validação com a instalação real continuam pendentes.
2. **Buffer funcional:** implementar fornecimento de dados, coerência e latência do buffer, ou confirmar com o professor o recorte de instrumentação. O protótipo atual registra identificadores de blocos e contadores, preservando o comportamento efetivo do LRU.
3. **Representatividade das amostras:** as janelas atuais são curtas e correspondem a fases específicas. Ampliar ou selecionar outras janelas antes de generalizar para aplicações completas; documentar qualquer mudança de escopo em relação à proposta.
4. **Artigo final:** integrar a metodologia e os resultados realmente executados, com as limitações acima. As medições iguais entre as políticas não estimam custo adicional nulo de uma defesa completa.

## Limite das conclusões

Os contadores representam evicções entre núcleos, inserções e correspondências de identificadores de blocos. Uma correspondência não é um acerto atendido pelo buffer. Os domínios são núcleos, inclusive quando as threads pertencem ao mesmo processo; tráfego sem domínio identificado é contado separadamente.

Os resultados não demonstram bloqueio de ataques, isolamento entre processos ou custo de uma implementação funcional TreasureCache. Eles fornecem uma avaliação reproduzível da instrumentação integrada à LLC, com os recortes de entrada e de execução explicitados.

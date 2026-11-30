# Lista de verificação do TP2

Atualizado em 30/11/2026. Os itens concluídos são sustentados pelos arquivos de evidência.

## Ambiente, código e testes

- [x] Ubuntu 24.04 no WSL2 operacional; GCC/G++ 13.3, Python e SCons disponíveis.
- [x] gem5 na tag v24.1.0.3, com checkout isolado e conjunto de alterações de integração compilado.
- [x] Preservar o binário e as evidências dos microbenchmarks anteriores.
- [x] Corrigir a associação de requisitantes aos núcleos e contar tráfego desconhecido separadamente.
- [x] Corrigir a troca de processos clonados e as referências futex ao trocar de CPU em SE.
- [x] Aprovar o teste de integração com dois filhos pthread, TLS, memória compartilhada, barreira e espera pelo término das threads.
- [x] Aprovar os 43 testes Python, inclusive parsing, FIFO, instalador e rejeição de pixels incorretos/quadros faltantes.
- [x] Preservar o domínio do núcleo entre Atomic e O3, inclusive nas linhas aquecidas antes da troca.

## Microbenchmarks

- [x] Três perfis de matriz e diagnóstico de colisão física.
- [x] Três repetições por perfil e política: 24 simulações aceitas.
- [x] Aquecimento, ROI e contagens reais preservados.
- [x] Auditoria de arquitetura e pares, tabelas, gráficos e proveniência.

## PARSEC

- [x] Baixar fonte e entradas com versão e checksum fixados.
- [x] Compilar x264 e freqmine para Linux.
- [x] Executar os comandos configurados até o fim no Ubuntu e no gem5 funcional.
- [x] Conferir as 18 contagens do freqmine simsmall, limiar 220.
- [x] Conferir exatamente os pixels do x264 sem perdas, QP=0, com dois quadros 640×360 de simsmall.
- [x] Registrar que esse x264 é uma variante reduzida, não o perfil-padrão com perdas.
- [x] Usar um processo compartilhado e threads reais.
- [x] Iniciar a janela x264 depois da atividade da segunda thread de trabalho; excluir a preparação serial freqmine.
- [x] Aquecer com O3 e medir a janela fixa, registrando todos os núcleos.
- [x] Executar três repetições por programa e política: 12 simulações aceitas.
- [x] Auditar hardware, política, entrada, instruções e tempo dos seis pares.
- [x] Produzir relatório, CSV, JSON e gráficos PNG/PDF do recorte PARSEC.
- [x] Preservar comandos, configurações, estatísticas, hashes e validações.

## Próxima etapa e escopo do artigo

- [x] Delimitar a avaliação como exploratória, usando as medições existentes de PARSEC e microbenchmarks.
- [x] Registrar que SPEC, prevista na proposta original, foi excluída deste recorte; não tratar a suíte como executada ou substituída pelos demais resultados.
- [x] Implementar e testar o fornecimento de dados, a coerência e a latência do buffer conforme a [especificação da demonstração](ESPECIFICACAO_DEMONSTRACAO_FUNCIONAL_TREASURECACHE.md) — concluído em Ruby `MESI_Two_Level` ([relatório](resultados_treasurecache_ruby/relatorio_treasurecache_ruby.md)).
- [ ] Integrar os resultados ao artigo, com as variantes, as janelas e as limitações declaradas.

O recorte exploratório `ClassicCache` registra identificadores e contadores sem servir dados; a demonstração funcional em Ruby `MESI_Two_Level` comprova recuperação de dados, temporização, mitigação no limiar DRAM (`100% -> 50%`) e custo em `O3CPU` nas cargas sintéticas avaliadas. As amostras são janelas curtas; conclusões sobre aplicações completas exigem seleção representativa de fases ou medições mais amplas.

Consulte [o relatório consolidado](RELATORIO_CONSOLIDADO_TP2.md), [os microbenchmarks](resultados_microbenchmarks/relatorio_microbenchmarks.md), [o relatório PARSEC](resultados_parsec/relatorio_parsec.md) e [a demonstração Ruby](resultados_treasurecache_ruby/relatorio_treasurecache_ruby.md).

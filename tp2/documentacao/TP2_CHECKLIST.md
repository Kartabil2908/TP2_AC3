# Lista de verificação do TP2

Atualizado em 29/11/2026. Os itens concluídos são sustentados pelos arquivos de evidência.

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

- [ ] Obter acesso autorizado ao SPEC CPU 2017.
- [ ] Preparar e validar mcf, gcc e perlbench com suas entradas reais.
- [x] Implementar runner SPEC pareado, com manifesto validado, hashes, isolamento dos arquivos de entrada, janela O3 fixa e análise automática.
- [ ] Executar e analisar os pares SPEC com os binaries e entradas licenciados; o runner ainda não foi validado em uma instalação real do SPEC.
- [ ] Implementar dados, coerência e latência do buffer ou confirmar o recorte de instrumentação com o professor.
- [ ] Integrar os resultados ao artigo, com as variantes, as janelas e as limitações declaradas.

O buffer atual registra identificadores de blocos e contadores. Ele não serve dados nem demonstra mitigação de ataques. Resultados iguais entre as políticas não significam custo adicional nulo de uma defesa funcional. As amostras são janelas curtas; conclusões sobre aplicações completas exigem uma seleção representativa de fases ou medições mais amplas.

Consulte [o estado e plano](RELATORIO_FALTANTES_E_PLANO_TP2.md), [os microbenchmarks](resultados_microbenchmarks/relatorio_microbenchmarks.md) e [o relatório PARSEC](resultados_parsec/relatorio_parsec.md).

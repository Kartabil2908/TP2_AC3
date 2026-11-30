# Trabalho Prático 2

Esta seção contém a proposta, o microbenchmark, o conjunto de alterações de integração e os scripts de execução do TP2.

- [Proposta](<./documentos/AC3___TP2.pdf>)
- [Microbenchmark](<./benchmarks/matrix_stride.c>)
- [Ambiente gem5](<./gem5/README.md>)
- [Documentação](<./documentacao/README.md>)
- [Testes](<./tests/run_matrix_stride_tests.ps1>)

Ubuntu 24.04 no WSL2 e os compiladores foram verificados em 29/11/2026.
A suíte de microbenchmarks usa O3CPU durante aquecimento e ROI e mantém
repetições pareadas. A configuração e a reprodução estão em
`gem5/reproduce_microbenchmarks.sh` e `gem5/README.md`.

O PARSEC foi obtido e compilado: x264 e freqmine, entrada simsmall, com
12 janelas O3 pareadas aceitas e saídas validadas. x264 usa dois quadros de
simsmall sem perdas; freqmine usa simsmall completo. Consulte
[a preparação PARSEC](<./parsec/README.md>) e
[o relatório](<./documentacao/resultados_parsec/relatorio_parsec.md>).

O recorte exploratório reúne 24 microbenchmarks e 12 medições PARSEC. SPEC
CPU 2017, prevista na proposta original, foi excluída deste escopo. A
instrumentação atual não serve dados pelo buffer nem demonstra mitigação;
consulte o [comparativo TP1–TP2](<./documentacao/RELATORIO_COMPARATIVO_TP1_TP2.md>)
e a [especificação da demonstração funcional](<./documentacao/ESPECIFICACAO_DEMONSTRACAO_FUNCIONAL_TREASURECACHE.md>).

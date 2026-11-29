# Checklist de execução do TP2

## Obrigatório para fechar o trabalho

- [ ] Habilitar virtualização na BIOS e instalar uma distro Linux no WSL.
- [ ] Instalar compilador, Python, SCons e dependências gem5 no Linux/WSL.
- [ ] Clonar o gem5 e fixar exatamente a tag `v24.1.0.3`.
- [ ] Aplicar `tp2/gem5/apply_gem5_overlay.py`.
- [ ] Compilar `build/X86/gem5.opt`.
- [ ] Compilar `tp2/benchmarks/matrix_stride` para Linux x86-64.
- [ ] Executar o runner matrix/stride.
- [ ] Obter e licenciar o SPEC CPU 2017.
- [ ] Obter o PARSEC 3.0 e compilar os bins de `x264` e `freqmine`.
- [ ] Criar o manifesto real substituindo os placeholders.
- [ ] Executar `tp2/gem5/run_tp2_workloads.py`.
- [ ] Gerar `summary.json`, `results.csv` e `results.md`.
- [ ] Conferir pelo menos três repetições por workload.
- [ ] Registrar hashes das entradas, comandos e versões.
- [ ] Produzir tabelas e gráficos no relatório final.

## Itens já disponíveis

- Overlay de substituição para a LLC.
- Configuração de O3CPU, L1 privadas e L2 compartilhada.
- Modo SE.
- Microbenchmark matrix/stride.
- Warm-up por fast-forward configurável.
- Estatísticas de IPC, misses da LLC e tempo.
- Testes locais de buffers e parsing.
- Runner matrix/stride e runner genérico de workloads.
- Agregador de resultados reais.

## Limitação conhecida

O buffer atual registra tags e evicções; ele não serve dados nem altera latência.
Não use os contadores como evidência de segurança até integrar uma SRAM auxiliar
com semântica funcional no caminho de miss/hit da LLC.

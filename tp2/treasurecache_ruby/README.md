# Demonstração funcional do TreasureCache em gem5 Ruby (`MESI_Two_Level`)

Esta pasta contém o overlay funcional do **TreasureCache** para o **gem5 v24.1.0.3** com protocolo Ruby **`MESI_Two_Level`**, os benchmarks sintéticos de validação (critérios A–D) e os scripts de execução, coleta e geração de gráficos.

## Estrutura

- [`src/`](./src): `RubyTreasureBuffer` (`TreasureBuffer.hh`, `TreasureBuffer.cc`, `RubyTreasureBuffer.py`), adaptações SLICC (`MESI_Two_Level-msg.sm`, `MESI_Two_Level-L1cache.sm`, `MESI_Two_Level-L2cache.sm`, `MESI_Two_Level-dir.sm`, `RubySlicc_Types.sm`, `StateMachine.py`) e scripts `SConscript`.
- [`configs/se_ruby_treasure.py`](./configs/se_ruby_treasure.py): configuração em modo SE com `TimingSimpleCPU` ou `O3CPU`, `2` núcleos, L1I `32 KiB`, L1D `64 KiB`, L2 compartilhada `2 MiB` (16 vias) e parâmetros do `RubyTreasureBuffer`.
- [`benchmarks/`](./benchmarks): `roundtrip_test.c` (critério A), `timing_bench.c` (critério B) e `mitigation_bench.c` (critério C).
- [`apply_ruby_overlay.py`](./apply_ruby_overlay.py) e [`generate_overlay.py`](./generate_overlay.py): geração e aplicação reproduzível do overlay sobre uma árvore limpa do gem5 `v24.1.0.3`.
- [`run_experiments.py`](./run_experiments.py), [`collect_results.py`](./collect_results.py) e [`plot_treasure_results.py`](./plot_treasure_results.py): execução das etapas A–D, consolidação em JSON e geração de figuras em português do Brasil.

## Reprodução (WSL2 / Ubuntu 24.04)

```sh
python3 tp2/treasurecache_ruby/apply_ruby_overlay.py /caminho/para/gem5-v24.1.0.3
cd /caminho/para/gem5-v24.1.0.3
scons build/X86/gem5.opt -j8
scons -C util/m5 build/x86/out/libm5.a -j4

# Compilar benchmarks estáticos com marcadores m5
for name in roundtrip_test timing_bench mitigation_bench; do
  gcc -O2 -Wall -Wextra -std=c11 -static -DGEM5_M5OPS \
    -I/caminho/para/gem5-v24.1.0.3/include \
    tp2/treasurecache_ruby/benchmarks/${name}.c \
    /caminho/para/gem5-v24.1.0.3/util/m5/build/x86/out/libm5.a \
    -o ~/treasure_bins/${name}_gem5
done

python3 tp2/treasurecache_ruby/run_experiments.py \
  --gem5-bin /caminho/para/gem5-v24.1.0.3/build/X86/gem5.opt \
  --bins-dir ~/treasure_bins \
  --out-dir ~/treasure_results \
  --stage all
```

Os resultados consolidados, hashes e gráficos estão em [`../documentacao/resultados_treasurecache_ruby/relatorio_treasurecache_ruby.md`](../documentacao/resultados_treasurecache_ruby/relatorio_treasurecache_ruby.md).

#!/usr/bin/env python3
'Gera relatório PARSEC em português do Brasil e gráficos a partir de execuções auditadas.'
import argparse
import json
import hashlib
from pathlib import Path


def integer(value):
    return f"{value:,}".replace(",", ".")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--results", type=Path, required=True)
    parser.add_argument("--plot", action="store_true")
    args = parser.parse_args()
    root = args.results.resolve()
    summary = json.loads((root / "summary.json").read_text())
    audit = json.loads((root / "audit.json").read_text())
    provenance = json.loads((root / "provenance.json").read_text())
    if provenance.get("status") != "complete":
        raise RuntimeError("Results are provisional until functional validation and audit pass")
    if not audit["actual_hardware_policies_roi_and_threads_verified"] or audit["runs"] != len(summary["runs"]):
        raise RuntimeError("Missing or inconsistent audit")
    rows = summary["aggregates"]
    if args.plot:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        import numpy as np
        folder = root / "figures"
        folder.mkdir(exist_ok=True)
        fig, axes = plt.subplots(1, 3, figsize=(12, 4.4))
        fields = [("ipc_aggregate", "IPC agregado", 1),
                  ("l2_miss_rate", 'Falhas da LLC (%)', 100),
                  ("sim_seconds", "Tempo da janela (µs)", 1e6)]
        names = ["x264", "freqmine"]
        for axis, (field, title, scale) in zip(axes, fields):
            x = np.arange(2)
            maximum = 0
            for offset, policy, label, color in ((-.18, "lru", "LRU", "#687780"),
                                                  (.18, "treasure_lru", 'Treasure-LRU (identificadores de blocos)', "#008d87")):
                selected = [next(r for r in rows if r["workload"] == name and r["policy"] == policy) for name in names]
                values = [r[field + "_mean"] * scale for r in selected]
                errors = [r[field + "_stddev"] * scale for r in selected]
                maximum = max(maximum, max(a+b for a,b in zip(values, errors)))
                axis.bar(x+offset, values, .34, yerr=errors, capsize=3, color=color, label=label)
            for index, name in enumerate(names):
                value = next(r for r in rows if r["workload"] == name and r["policy"] == "lru")[field + "_mean"] * scale
                label_y = value-7 if field == "l2_miss_rate" and value > 85 else value+maximum*.045
                axis.text(index, label_y, f"{value:.3f}", ha="center", fontsize=10,
                          bbox={"facecolor": "white", "edgecolor": "none", "pad": 1, "alpha": .9})
            axis.set_xticks(x, ["x264\nQP=0 · 2 quadros", "freqmine\nsimsmall"])
            axis.set_title(title, fontsize=11)
            axis.set_ylim(0, 100 if field == "l2_miss_rate" else (maximum * 1.25 if maximum else 1))
            axis.grid(axis="y", alpha=.2)
            axis.set_axisbelow(True)
            axis.spines[["top", "right"]].set_visible(False)
        fig.suptitle("PARSEC simsmall — janelas O3 pareadas", fontsize=15)
        handles, labels = axes[0].get_legend_handles_labels()
        fig.legend(handles, labels, loc="lower center", ncol=2, frameon=False, bbox_to_anchor=(.5, .035))
        fig.text(.5, .005, 'Média ± desvio padrão amostral; instrumentação de identificadores de blocos; tempo parcial da ROI', ha="center", fontsize=9)
        fig.tight_layout(rect=(0, .14, 1, .92))
        fig.savefig(folder / "comparacao_parsec.png", dpi=300, bbox_inches="tight", pad_inches=.15)
        fig.savefig(folder / "comparacao_parsec.pdf", bbox_inches="tight", pad_inches=.15)
        plt.close(fig)
        (folder / "plot_environment.json").write_text(json.dumps({"matplotlib": matplotlib.__version__, "numpy": np.__version__,
             "summary_sha256": hashlib.sha256((root / "summary.json").read_bytes()).hexdigest()}, indent=2) + "\n")
    setting = json.loads((root / summary["runs"][0]["directory"] / "workload.json").read_text())
    installation = provenance["installation"]
    text = ["# PARSEC no gem5: x264 e freqmine", "",
            "## Escopo", "",
            f"Foram executadas {len(summary['runs'])} simulações O3 reais: dois programas PARSEC, três repetições por programa e duas políticas. São amostras curtas da entrada simsmall, separadas dos 24 testes anteriores de microbenchmarks. SPEC não foi usado nesta etapa.", "",
            'O protótipo Treasure-LRU registra identificadores de blocos e contadores, preservando o LRU efetivo. Não serve dados, não modela latência de proteção e não demonstra eficácia contra ataques.', "",
            "O x264 usa modo sem perdas (QP=0), limitado aos dois primeiros quadros 640×360 da entrada simsmall. O freqmine usa a entrada simsmall completa, kosarak_250k.dat, limiar 220. A variante x264 é explícita e não representa a configuração-padrão com perdas da suíte.", "",
            "## Obtenção e validação", "",
            f"Código: [darchr/parsec-benchmark]({installation['source_url']}), commit `{installation['source_revision']}`, versão `{installation['version']}`. Entradas: [arquivo de simulação]({installation['input_url']}), SHA-256 `{installation['input_archive_sha256']}`.", "",
            'Foram compiladas versões estáticas nativas e gem5 com GCC/G++ 13.3 no Ubuntu 24.04/WSL2. x264 usa pthreads, sem código em linguagem de montagem; freqmine usa OpenMP. As opções de compilação de compatibilidade incluem -fno-strict-aliasing e -fno-aggressive-loop-optimizations. O adaptador de marcadores de integração utiliza as posições originais da ROI; os algoritmos PARSEC foram preservados.', "",
            "Os comandos configurados terminaram no Ubuntu e no gem5 com AtomicSimpleCPU, com criação real de threads. No x264, todos os bytes dos dois quadros YUV420 decodificados coincidiram exatamente com a entrada original, tanto na execução nativa quanto no gem5. Os arquivos H.264 podem ter bytes diferentes; a igualdade exigida é a dos pixels sem perdas, sem tolerância numérica. As 18 contagens do histograma freqmine coincidiram. Esses tempos funcionais não entram nas tabelas O3.", "",
            'O mesmo executável ELF do x264 foi usado no Linux e no gem5; uma variável habilita apenas os marcadores gem5. A validação funcional freqmine aproveita o simulador preservado e o executável inalterado. A validação x264 e as medições usam a recompilação com duas correções SE: transferir o processo clonado ao trocar de CPU e acordar o contexto atual nas filas futex. O binário medido passou um teste com dois filhos pthread, TLS, memória compartilhada, barreira e espera pelo término das threads. Os hashes das versões usadas estão separados na proveniência.', "",
            "## Método de medição", "",
            "- gem5 v24.1.0.3 com o mesmo binário instrumentado das duas políticas.",
            "- Quatro núcleos O3, 2 GHz; L1I 32 KiB e L1D 64 KiB privadas, 8 vias; L2 compartilhada 2 MiB, 16 vias; linhas de 64 bytes; sem prefetcher; 8 GiB DDR3_1600_8x8.",
            '- Um processo compartilhado por programa, com threads reais, em vez de cópias independentes do aplicativo. Duas threads de trabalho solicitadas; contextos auxiliares e ociosidade são registrados.',
            f"- Após o marcador PARSEC de início da ROI, o núcleo 1 executa {integer(setting['warmup_insts'])} instruções de aquecimento. Em seguida zera-se a estatística e mede-se uma janela de {integer(setting['roi_insts'])} instruções nesse núcleo. Os demais núcleos continuam concorrentes.",
            '- Preparação com AtomicSimpleCPU após o marcador PARSEC até o núcleo 2 do x264, correspondente à segunda thread de trabalho, executar um milhão de instruções; no freqmine, aguarda-se mil instruções no núcleo 1 após sua preparação serial. Trocam-se os quatro núcleos para O3 antes do aquecimento e da reinicialização dos contadores. O núcleo 1 continua sendo a referência da janela O3 nos dois casos. A preparação e a troca ficam fora das métricas; as caches são preservadas e há aquecimento adicional O3.',
            "- A janela pode ultrapassar a meta em até 15 instruções no último lote aposentado. As contagens reais por núcleo ficam em roi.json.",
            "- config.json registra a configuração inicial, com Atomic ativo e O3 inicialmente desligado. A execução da janela O3 é conferida pelos ticks de troca em roi.json e pelos contadores system.switch_cpus*.commitStats0.numInsts, não pelo estado inicial switched_out.",
            "- IPC agregado = soma das instruções aposentadas / ciclos simulados da janela a 2 GHz. Inclui ociosidade; não é a média dos IPCs dos núcleos ativos. O CSV também fornece IPC agregado / quatro núcleos.",
            '- Taxa de falhas = falhas/acessos da L2. Tempo = simTicks/simFreq, restrito à janela, não o tempo total do programa.',
            "- Arquitetura, entrada, binários e parâmetros iguais dentro de cada par. A auditoria compara também a janela efetivamente executada.", "",
            "## Resultados", "",
            "Valores apresentados como média ± desvio padrão amostral de três repetições.", "",
            '| Programa | Política | IPC agregado | Falhas da LLC (%) | Tempo parcial (µs) |',
            "|---|---|---:|---:|---:|"]
    for row in rows:
        text.append(f"| {row['workload']} | {row['policy']} | {row['ipc_aggregate_mean']:.6f} ± {row['ipc_aggregate_stddev']:.6f} | {100*row['l2_miss_rate_mean']:.6f} ± {100*row['l2_miss_rate_stddev']:.6f} | {1e6*row['sim_seconds_mean']:.6f} ± {1e6*row['sim_seconds_stddev']:.6f} |")
    text += ["", 'Variação percentual: (Treasure − LRU) / LRU × 100. Referência zero seria indicado como N/A.', "",
             '| Programa | Δ IPC agregado (%) | Δ taxa de falhas (%) | Δ tempo (%) |', "|---|---:|---:|---:|"]
    for name in ("x264", "freqmine"):
        baseline = next(r for r in rows if r["workload"] == name and r["policy"] == "lru")
        treasure = next(r for r in rows if r["workload"] == name and r["policy"] == "treasure_lru")
        deltas = []
        for field in ("ipc_aggregate_mean", "l2_miss_rate_mean", "sim_seconds_mean"):
            deltas.append("N/A" if baseline[field] == 0 else f"{100*(treasure[field]-baseline[field])/baseline[field]:.6f}")
        text.append("| " + " | ".join([name] + deltas) + " |")
    text += ["", "![Comparação PARSEC](figures/comparacao_parsec.png)", "",
             "## Atividade por núcleo e contadores", "",
             "| Programa | Repetição | Instruções na janela [CPU0, CPU1, CPU2, CPU3] | Evicções cruzadas | Inserções | Sobrescritas | Candidatos | Evicções sem domínio |",
             "|---|---:|---|---:|---:|---:|---:|---:|"]
    for run in summary["runs"]:
        if run["policy"] != "treasure_lru":
            continue
        m = run["measurements"]
        c = m["treasure_counters"]
        text.append(f"| {run['name']} | {run['repetition']} | {m['instructions_per_core']} | {int(c['crossDomainEvictions'])} | {int(c['bufferInsertions'])} | {int(c['bufferOverwrites'])} | {int(c['candidateHits'])} | {int(c['unknownDomainEvictions'])} |")
    text += ["", 'Candidatos são correspondências de identificadores de blocos, não acertos atendidos. A reinicialização dos contadores preserva o conteúdo das caches e do buffer; uma correspondência pode vir de inserção durante o aquecimento. Tráfego sem domínio reconhecido é contado separadamente. Os domínios são núcleos, mesmo quando as threads pertencem ao mesmo processo; não equivalem automaticamente a domínios de segurança.', "",
             "Aliases explícitos, como cpu0|switch_cpus0, mantêm o mesmo domínio antes e depois da troca de modelo de CPU. Linhas aquecidas com Atomic preservam sua identificação na fase O3. A coleta inicial sem esses aliases foi excluída da análise de contadores.", "",
             "## Interpretação e limites", "",
             'As duas políticas produziram as mesmas métricas e contagens efetivas de instruções dentro de cada par. Esse resultado é coerente com uma instrumentação que mantém o LRU e não altera os dados ou a latência dos acessos. Não permite afirmar custo adicional nulo de uma defesa funcional.', "",
             "As repetições usam as mesmas entradas e parâmetros determinísticos. Desvio padrão zero não mede a variabilidade de outras entradas, fases do programa ou arquiteturas. As janelas são curtas e podem refletir forte desequilíbrio de trabalho entre núcleos; consulte as contagens, sem presumir quatro núcleos computando simultaneamente.", "",
             "A tentativa inicial do x264 com QP=20 apresentou diferenças nos pixels ao comparar Linux e gem5 e foi excluída. O modo QP=0 foi escolhido para permitir uma verificação exata contra a entrada. Essa escolha muda a configuração do codificador; os dados não devem ser apresentados como resultados do perfil-padrão PARSEC x264 nem extrapolados para todos os modos de compressão.", "",
             "Esta etapa resolve a obtenção, compilação e execução validada do PARSEC e acrescenta amostras de desempenho reproduzíveis. A avaliação integral da proposta ainda depende do SPEC, de janelas representativas mais longas e da semântica funcional/latência do buffer, ou de revisão explícita do escopo acadêmico.", "",
             "## Evidências", "",
             "- runs.json e summary.json: execuções e agregados; results.csv: tabela para análise.",
             "- audit.json: conferência dos pares, arquitetura, instruções, tempo e políticas.",
             "- provenance.json: versões, fontes, hashes, validações e binários.",
             '- x264/rep*/ e freqmine/rep*/: stats.txt, config.json, config.ini, carga de trabalho.json, roi.json e logs.',
             "- Diretórios native_validation e gem5_validation no pacote: saídas completas e comparações de correção.",
             "- tp2/parsec/README.md e reproduce_parsec.sh: comandos de reprodução; SPEC não é baixado pelo script.", ""]
    (root / "relatorio_parsec.md").write_text("\n".join(text), encoding="utf-8")
    print(root / "relatorio_parsec.md")


if __name__ == "__main__":
    main()

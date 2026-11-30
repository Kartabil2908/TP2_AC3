#!/usr/bin/env python3
'Gera gráficos das médias e dos desvios padrão dos pares medidos no gem5.'
import argparse
import hashlib
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--summary", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np

    summary = json.loads(args.summary.read_text(encoding="utf-8"))
    data = summary["aggregates"]
    if not data:
        parser.error("No measured aggregates to plot")
    if any(row["repetitions"] < 2 for row in data):
        parser.error("At least two repetitions are required for standard-deviation error bars")
    output = args.output_dir.resolve()
    output.mkdir(parents=True, exist_ok=args.overwrite)
    positions = np.arange(len(data))
    figure, axes = plt.subplots(1, 3, figsize=(12.6, 4.5), constrained_layout=True)
    labels = {"llc_resident": "Residente\nna LLC", "sequential": "Sequencial", "strided": "Com saltos",
              "controlled_collision": "Colis\u00e3o\ncontrolada"}
    for axis, metric, ylabel, factor in zip(
        axes, ("ipc", "miss_rate", "seconds"),
        ("IPC m\u00e9dio (instru\u00e7\u00f5es/ciclo)", 'Taxa de falhas da LLC (%)', "Tempo simulado da ROI (\u00b5s)"),
        (1, 100, 1e6),
    ):
        highest = 0.0
        grouped_means = {}
        for offset, policy, color, title in ((-0.19, "lru", "#63737e", "LRU"),
                                             (0.19, "treasure", "#19866b", "Treasure (instrumenta\u00e7\u00e3o)")):
            key = policy + "_" + metric
            means = [row[key + "_mean"] * factor for row in data]
            deviations = [(row[key + "_stdev"] or 0) * factor for row in data]
            highest = max(highest, max(mean + deviation for mean, deviation in zip(means, deviations)))
            grouped_means[policy] = means
            axis.bar(positions + offset, means, 0.36, yerr=deviations,
                     capsize=3, label=title, color=color)
        for index, (baseline, measured) in enumerate(zip(grouped_means["lru"], grouped_means["treasure"])):
            if abs(baseline - measured) < 1e-12:
                axis.annotate(f"{baseline:.3g}", (positions[index], baseline),
                              xytext=(0, 6), textcoords="offset points", ha="center", fontsize=8)
            else:
                for offset, value, height in ((-0.19, baseline, 5), (0.19, measured, 17)):
                    axis.annotate(f"{value:.3g}", (positions[index] + offset, value),
                                  xytext=(0, height), textcoords="offset points", ha="center", fontsize=8)
        axis.set_ylabel(ylabel)
        axis.set_xticks(positions, [labels.get(row["name"], row["name"]) for row in data], rotation=15)
        axis.set_ylim(0, highest * 1.25 if highest > 0 else 1)
        if metric == "miss_rate":
            axis.set_ylim(0, max(highest * 1.12, 1))
            axis.set_yticks([value for value in range(0, 101, 20) if value <= highest * 1.12])
        axis.spines[["top", "right"]].set_visible(False)
        axis.grid(axis="y", alpha=0.2)
        axis.set_axisbelow(True)
    handles, names = axes[0].get_legend_handles_labels()
    figure.legend(handles, names, loc="outside upper center", ncol=2, frameon=False)
    for suffix in ("png", "pdf"):
        figure.savefig(output / f"comparacao_microbenchmarks.{suffix}", dpi=300)
    plt.close(figure)
    (output / "plot_environment.json").write_text(json.dumps({
        "matplotlib": matplotlib.__version__, "numpy": np.__version__,
        "summary_sha256": hashlib.sha256(args.summary.read_bytes()).hexdigest(),
        "error_bars": 'desvio padrão amostral das repetições medidas',
    }, indent=2) + "\n", encoding="utf-8")
    print(output / "comparacao_microbenchmarks.png")


if __name__ == "__main__":
    main()

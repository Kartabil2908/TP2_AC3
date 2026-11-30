#!/usr/bin/env python3
"""Generate Brazilian Portuguese figures for the TreasureCache Ruby demo."""
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

SUMMARY_PATH = (
    Path(__file__).resolve().parents[1]
    / "documentacao"
    / "resultados_treasurecache_ruby"
    / "summary.json"
)
OUT_DIR = SUMMARY_PATH.parent / "figures"


def save_fig(fig: plt.Figure, stem: str) -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for ext in ("png", "pdf"):
        fig.savefig(OUT_DIR / f"{stem}.{ext}", dpi=200, bbox_inches="tight")
    plt.close(fig)


def plot_timing(data: dict) -> None:
    configs = [
        ("baseline_lru", "LRU base\n(desativado)"),
        ("treasure_lat2", "TreasureCache\n(latência = 2)"),
        ("treasure_lat0", "TreasureCache\n(latência = 0)"),
    ]
    x = np.arange(len(configs))
    w = 0.25

    llc = [data[k]["parsed"]["llc_cycles"] for k, _ in configs]
    buf = [data[k]["parsed"]["buf_cycles"] for k, _ in configs]
    mem = [data[k]["parsed"]["mem_cycles"] for k, _ in configs]

    fig, ax = plt.subplots(figsize=(7.5, 4.2))
    b1 = ax.bar(x - w, llc, w, label="Acerto na LLC", color="#2b6cb0")
    b2 = ax.bar(x, buf, w, label="Linha alvo (Buffer / DRAM na base)", color="#2f855a")
    b3 = ax.bar(x + w, mem, w, label="Acesso à memória (DRAM)", color="#c53030")

    for bars in (b1, b2, b3):
        ax.bar_label(bars, padding=2, fontsize=9)

    ax.set_xticks(x, [lbl for _, lbl in configs])
    ax.set_ylabel("Latência medida na CPU (ciclos)")
    ax.set_title("Temporização isolada dos três caminhos (TimingSimpleCPU)")
    ax.set_ylim(0, max(mem) * 1.2)
    ax.grid(axis="y", linestyle="--", alpha=0.4)
    ax.legend(frameon=False, loc="upper left")
    save_fig(fig, "temporizacao_caminhos")


def plot_mitigation(data: dict) -> None:
    configs = [
        ("baseline_lru", "LRU base"),
        ("treasure_lat2", "Treasure (lat=2)"),
        ("treasure_lat0", "Treasure (lat=0)"),
    ]
    x = np.arange(len(configs))
    w = 0.25

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.0, 4.3))

    for idx, (mode, label, color) in enumerate([
        ("no_conflict", "Sem conflito (LLC)", "#2b6cb0"),
        ("cross_conflict", "Conflito cruzado", "#c53030"),
        ("same_domain", "Mesmo domínio", "#718096"),
    ]):
        means = [data[k][mode]["mean_cycles"] for k, _ in configs]
        stds = [data[k][mode]["stdev_cycles"] for k, _ in configs]
        bars = ax1.bar(
            x + (idx - 1) * w, means, w, yerr=stds, capsize=3, label=label, color=color
        )
        ax1.bar_label(bars, fmt="%.1f", padding=2, fontsize=8)

    ax1.axhline(28.0, color="#1a202c", linestyle="--", linewidth=1.2, label="Limiar DRAM (28 ciclos)")
    ax1.set_xticks(x, [lbl for _, lbl in configs])
    ax1.set_ylabel("Latência média de recarga (ciclos)")
    ax1.set_title("Latência por regime (20 rodadas pareadas)")
    ax1.set_ylim(0, 46)
    ax1.grid(axis="y", linestyle="--", alpha=0.4)
    ax1.legend(frameon=False, fontsize=8, loc="upper right")

    dram_acc = [data[k]["classification"]["dram_threshold_accuracy"] * 100.0 for k, _ in configs]
    ora_acc = [data[k]["classification"]["oracle_threshold_accuracy"] * 100.0 for k, _ in configs]
    b1 = ax2.bar(x - 0.18, dram_acc, 0.36, label="Limiar DRAM (28 ciclos)", color="#2f855a")
    b2 = ax2.bar(x + 0.18, ora_acc, 0.36, label="Limiar oráculo (1 ciclo)", color="#d69e2e")
    ax2.axhline(50.0, color="#4a5568", linestyle=":", linewidth=1.2, label="Acaso (50%)")
    ax2.bar_label(b1, fmt="%.0f%%", padding=2, fontsize=9)
    ax2.bar_label(b2, fmt="%.0f%%", padding=2, fontsize=9)
    ax2.set_xticks(x, [lbl for _, lbl in configs])
    ax2.set_ylabel("Acurácia do observador (%)")
    ax2.set_title("Capacidade de distinção (conflito cruzado vs sem conflito)")
    ax2.set_ylim(0, 115)
    ax2.grid(axis="y", linestyle="--", alpha=0.4)
    ax2.legend(frameon=False, fontsize=8, loc="upper right")

    save_fig(fig, "mitigacao_classificacao")


def plot_cost(data: dict) -> None:
    workloads = [
        ("controlled_collision", "Colisão controlada\n(32 linhas no conjunto)"),
        ("matrix_strided", "Matriz com saltos\n(256x2048, 16/1)"),
    ]
    x = np.arange(len(workloads))
    w = 0.32

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.2, 4.1))

    ipc_base = [data[k]["baseline_lru"]["ipc_mean"] for k, _ in workloads]
    ipc_tr = [data[k]["treasure_enabled"]["ipc_mean"] for k, _ in workloads]
    b1 = ax1.bar(x - w / 2, ipc_base, w, label="LRU base", color="#718096")
    b2 = ax1.bar(x + w / 2, ipc_tr, w, label="TreasureCache", color="#2b6cb0")
    ax1.bar_label(b1, fmt="%.3f", padding=2, fontsize=9)
    ax1.bar_label(b2, fmt="%.3f", padding=2, fontsize=9)
    ax1.set_xticks(x, [lbl for _, lbl in workloads])
    ax1.set_ylabel("IPC médio (2 núcleos)")
    ax1.set_title("Desempenho na ROI (O3CPU)")
    ax1.set_ylim(0, max(ipc_tr) * 1.22)
    ax1.grid(axis="y", linestyle="--", alpha=0.4)
    ax1.legend(frameon=False, loc="upper left")

    ms_base = [data[k]["baseline_lru"]["roi"]["roi_ticks"] / 1e9 for k, _ in workloads]
    ms_tr = [data[k]["treasure_enabled"]["roi"]["roi_ticks"] / 1e9 for k, _ in workloads]
    b3 = ax2.bar(x - w / 2, ms_base, w, label="LRU base", color="#718096")
    b4 = ax2.bar(x + w / 2, ms_tr, w, label="TreasureCache", color="#2f855a")
    ax2.bar_label(b3, fmt="%.3f", padding=2, fontsize=9)
    ax2.bar_label(b4, fmt="%.3f", padding=2, fontsize=9)
    ax2.set_xticks(x, [lbl for _, lbl in workloads])
    ax2.set_ylabel("Tempo simulado da ROI (ms)")
    ax2.set_title("Tempo da ROI (200 mil instruções no núcleo 0)")
    ax2.set_ylim(0, max(ms_base) * 1.2)
    ax2.grid(axis="y", linestyle="--", alpha=0.4)
    ax2.legend(frameon=False, loc="upper right")

    save_fig(fig, "custo_o3cpu")


def plot_dram_and_buffer(data: dict) -> None:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.6, 4.1))

    # Left: Memory accesses (LRU base vs TreasureCache) in O3CPU
    workloads = [
        ("controlled_collision", "Colisão controlada"),
        ("matrix_strided", "Matriz com saltos"),
    ]
    x = np.arange(len(workloads))
    w = 0.32
    mem_base = [data[k]["baseline_lru"]["treasure_stats"]["memoryAccesses"] for k, _ in workloads]
    mem_tr = [data[k]["treasure_enabled"]["treasure_stats"]["memoryAccesses"] for k, _ in workloads]
    b1 = ax1.bar(x - w / 2, mem_base, w, label="LRU base (DRAM)", color="#c53030")
    b2 = ax1.bar(x + w / 2, mem_tr, w, label="TreasureCache (DRAM)", color="#2f855a")
    ax1.bar_label(b1, fmt="%d", padding=2, fontsize=9)
    ax1.bar_label(b2, fmt="%d", padding=2, fontsize=9)
    ax1.set_xticks(x, [lbl for _, lbl in workloads])
    ax1.set_ylabel("Acessos encaminhados à DRAM")
    ax1.set_title("Redução de tráfego à memória (O3CPU)")
    ax1.set_ylim(0, max(mem_base) * 1.18)
    ax1.grid(axis="y", linestyle="--", alpha=0.4)
    ax1.legend(frameon=False, loc="upper right")

    # Right: Internal buffer ownership & replacement events in matrix_strided
    st = data["matrix_strided"]["treasure_enabled"]["treasure_stats"]
    ev_labels = [
        "Ocupação\nmáxima",
        "Invalidações\nde posse",
        "Evicções\nseguras",
        "Inserções\ndescartadas",
    ]
    ev_vals = [
        st["peakOccupancy"],
        st["ownershipInvalidations"],
        st["secureEvictions"],
        st["insertionsDropped"],
    ]
    x2 = np.arange(len(ev_labels))
    b3 = ax2.bar(x2, ev_vals, width=0.5, color=["#2b6cb0", "#d69e2e", "#2f855a", "#718096"])
    ax2.bar_label(b3, fmt="%d", padding=2, fontsize=9)
    ax2.set_xticks(x2, ev_labels, fontsize=8.5)
    ax2.set_ylabel("Contagem na ROI")
    ax2.set_title("Gestão de posse no buffer (Matriz com saltos)")
    ax2.set_ylim(0, max(ev_vals) * 1.18)
    ax2.grid(axis="y", linestyle="--", alpha=0.4)

    save_fig(fig, "dram_e_eventos_buffer")


def main() -> None:
    summary = json.loads(SUMMARY_PATH.read_text(encoding="utf-8"))
    plot_timing(summary["B_timing"])
    plot_mitigation(summary["C_mitigation"])
    plot_cost(summary["D_cost"])
    plot_dram_and_buffer(summary["D_cost"])
    print(f"Figuras geradas em {OUT_DIR}")


if __name__ == "__main__":
    main()

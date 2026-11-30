#!/usr/bin/env python3
"""Generate Brazilian Portuguese figures for RELATORIO_COMPARATIVO_TP1_TP2.md."""
import csv
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
TP1_CSV = ROOT / "tp1" / "resultados" / "treasure-lru" / "comparacao.csv"
RUBY_JSON = (
    ROOT / "tp2" / "documentacao" / "resultados_treasurecache_ruby" / "summary.json"
)
OUT_DIR = ROOT / "tp2" / "documentacao" / "figures_comparativo"


def save_fig(fig: plt.Figure, stem: str) -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for ext in ("png", "pdf"):
        fig.savefig(OUT_DIR / f"{stem}.{ext}", dpi=200, bbox_inches="tight")
    plt.close(fig)


def load_tp1_deltas() -> tuple[dict[str, float], dict[str, int]]:
    rows = list(csv.DictReader(TP1_CSV.open(encoding="utf-8")))
    by_scen = {}
    for r in rows:
        by_scen.setdefault(r["scenario"], {})[r["policy"]] = r
    deltas = {}
    cands = {}
    for scen, pols in by_scen.items():
        ipc_lru = float(pols["lru"]["ipc"])
        ipc_tr = float(pols["treasure"]["ipc"])
        deltas[scen] = ((ipc_tr - ipc_lru) / ipc_lru) * 100.0
        cands[scen] = int(pols["treasure"]["candidate_hits"])
    return deltas, cands


def plot_ipc_delta(tp1_deltas: dict[str, float], ruby: dict) -> None:
    d_cost = ruby["D_cost"]
    cc_delta = (
        (d_cost["controlled_collision"]["treasure_enabled"]["ipc_mean"]
         - d_cost["controlled_collision"]["baseline_lru"]["ipc_mean"])
        / d_cost["controlled_collision"]["baseline_lru"]["ipc_mean"]
    ) * 100.0
    ms_delta = (
        (d_cost["matrix_strided"]["treasure_enabled"]["ipc_mean"]
         - d_cost["matrix_strided"]["baseline_lru"]["ipc_mean"])
        / d_cost["matrix_strided"]["baseline_lru"]["ipc_mean"]
    ) * 100.0

    labels = [
        "TP1: stress\n(ChampSim)",
        "TP1: base\n(ChampSim)",
        "TP2 Classic:\nmicros (4x)",
        "TP2 Classic:\nPARSEC (2x)",
        "TP2 Ruby:\ncolisão (O3)",
        "TP2 Ruby:\nmatriz (O3)",
    ]
    values = [
        tp1_deltas["stress"],
        tp1_deltas["base"],
        0.0,
        0.0,
        cc_delta,
        ms_delta,
    ]
    colors = ["#a0aec0", "#a0aec0", "#718096", "#718096", "#2b6cb0", "#2f855a"]

    x = np.arange(len(labels))
    fig, ax = plt.subplots(figsize=(9.6, 4.3))
    bars = ax.bar(x, values, width=0.56, color=colors)
    ax.axhline(0.0, color="#2d3748", linewidth=1.0)
    ax.bar_label(bars, fmt="%+.1f%%", padding=3, fontsize=9)
    ax.set_xticks(x, labels, fontsize=8.5)
    ax.set_ylabel("Variação de IPC vs. LRU de referência (%)")
    ax.set_title("Impacto relativo de IPC: instrumentação (TP1/TP2 Classic) vs. buffer funcional (TP2 Ruby)")
    ax.set_ylim(-5, max(values) * 1.22)
    ax.grid(axis="y", linestyle="--", alpha=0.4)
    save_fig(fig, "evolucao_ipc_relativo")


def plot_hits_and_mitigation(tp1_cands: dict[str, int], ruby: dict) -> None:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.2, 4.3))

    # Left panel: candidate tag matches (no data returned) vs real buffer data returns
    cats = [
        "TP1\nstress\n(só tag)",
        "TP2 Classic\ncolisão\n(só tag)",
        "TP2 Ruby\nroundtrip\n(dados)",
        "TP2 Ruby\nmatriz\n(dados)",
        "TP2 Ruby\ncolisão\n(dados)",
    ]
    vals = [
        tp1_cands["stress"],
        10395,
        int(ruby["A_correctness"]["treasure_enabled"]["treasure_stats"]["bufferDataReturns"]),
        int(ruby["D_cost"]["matrix_strided"]["treasure_enabled"]["treasure_stats"]["bufferDataReturns"]),
        int(ruby["D_cost"]["controlled_collision"]["treasure_enabled"]["treasure_stats"]["bufferDataReturns"]),
    ]
    cols = ["#d69e2e", "#dd6b20", "#2f855a", "#2f855a", "#2b6cb0"]
    x1 = np.arange(len(cats))
    b1 = ax1.bar(x1, vals, width=0.55, color=cols)
    ax1.set_yscale("log")
    ax1.bar_label(b1, fmt="%d", padding=2, fontsize=8.5)
    ax1.set_xticks(x1, cats, fontsize=8.5)
    ax1.set_ylabel("Eventos na janela (escala log)")
    ax1.set_title("Correspondência de tag vs. retorno real de dados")
    ax1.set_ylim(10, max(vals) * 3.5)
    ax1.grid(axis="y", linestyle="--", alpha=0.4)

    # Right panel: DRAM-threshold observer accuracy in Stage C
    m_cats = ["LRU base\n(sem proteção)", "TreasureCache\n(latência = 2)", "TreasureCache\n(latência = 0)"]
    c_data = ruby["C_mitigation"]
    accs = [
        c_data["baseline_lru"]["classification"]["dram_threshold_accuracy"] * 100.0,
        c_data["treasure_lat2"]["classification"]["dram_threshold_accuracy"] * 100.0,
        c_data["treasure_lat0"]["classification"]["dram_threshold_accuracy"] * 100.0,
    ]
    x2 = np.arange(len(m_cats))
    b2 = ax2.bar(x2, accs, width=0.48, color=["#c53030", "#2f855a", "#2b6cb0"])
    ax2.axhline(50.0, color="#4a5568", linestyle=":", linewidth=1.2, label="Acaso (50%)")
    ax2.bar_label(b2, fmt="%.0f%%", padding=2, fontsize=9)
    ax2.set_xticks(x2, m_cats, fontsize=8.5)
    ax2.set_ylabel("Acurácia do observador no limiar DRAM (%)")
    ax2.set_title("Mitigação medida no TP2 Ruby (não avaliada no TP1/Classic)")
    ax2.set_ylim(0, 118)
    ax2.grid(axis="y", linestyle="--", alpha=0.4)
    ax2.legend(frameon=False, loc="upper right", fontsize=8.5)

    save_fig(fig, "comparativo_evidencias_tp1_tp2")


def plot_ipc_absoluto(ruby: dict) -> None:
    d_cost = ruby["D_cost"]
    fig, (ax1, ax2, ax3) = plt.subplots(
        1, 3, figsize=(13.0, 4.2), gridspec_kw={"width_ratios": [1.1, 2.3, 1.2]}
    )

    # Panel 1: TP1 (ChampSim)
    tp1_labels = ["stress", "base\n(perlbench)"]
    tp1_lru = [0.00861, 1.857]
    tp1_tr = [0.00861, 1.857]
    x1 = np.arange(len(tp1_labels))
    w = 0.34
    b1a = ax1.bar(x1 - w / 2, tp1_lru, w, label="LRU base", color="#718096")
    b1b = ax1.bar(x1 + w / 2, tp1_tr, w, label="Treasure-LRU", color="#d69e2e")
    ax1.bar_label(b1a, fmt="%.3f", padding=2, fontsize=8)
    ax1.bar_label(b1b, fmt="%.3f", padding=2, fontsize=8)
    ax1.set_xticks(x1, tp1_labels, fontsize=8.5)
    ax1.set_ylabel("IPC")
    ax1.set_title("TP1 (ChampSim)")
    ax1.set_ylim(0, 2.25)
    ax1.grid(axis="y", linestyle="--", alpha=0.4)
    ax1.legend(frameon=False, fontsize=8, loc="upper left")

    # Panel 2: TP2 ClassicCache (36 execuções)
    c_labels = ["llc_res", "seq", "strided", "colisão", "freqmine*", "x264*"]
    c_vals = [1.605268, 0.318881, 0.337426, 1.101314, 0.561996, 3.289900]
    x2 = np.arange(len(c_labels))
    b2a = ax2.bar(x2 - w / 2, c_vals, w, label="LRU base", color="#718096")
    b2b = ax2.bar(x2 + w / 2, c_vals, w, label="Treasure-LRU", color="#dd6b20")
    ax2.bar_label(b2a, fmt="%.2f", padding=2, fontsize=7.5)
    ax2.bar_label(b2b, fmt="%.2f", padding=2, fontsize=7.5)
    ax2.set_xticks(x2, c_labels, fontsize=8)
    ax2.set_title("TP2 Exploratório (gem5 ClassicCache, O3)")
    ax2.set_ylim(0, 3.85)
    ax2.grid(axis="y", linestyle="--", alpha=0.4)
    ax2.legend(frameon=False, fontsize=8, loc="upper left")

    # Panel 3: TP2 Ruby MESI_Two_Level (O3CPU)
    r_labels = ["colisão\ncontrolada", "matriz\ncom saltos"]
    r_lru = [
        d_cost["controlled_collision"]["baseline_lru"]["ipc_mean"],
        d_cost["matrix_strided"]["baseline_lru"]["ipc_mean"],
    ]
    r_tr = [
        d_cost["controlled_collision"]["treasure_enabled"]["ipc_mean"],
        d_cost["matrix_strided"]["treasure_enabled"]["ipc_mean"],
    ]
    x3 = np.arange(len(r_labels))
    b3a = ax3.bar(x3 - w / 2, r_lru, w, label="LRU base", color="#718096")
    b3b = ax3.bar(x3 + w / 2, r_tr, w, label="TreasureCache", color="#2b6cb0")
    ax3.bar_label(b3a, fmt="%.3f", padding=2, fontsize=8)
    ax3.bar_label(b3b, fmt="%.3f", padding=2, fontsize=8)
    ax3.set_xticks(x3, r_labels, fontsize=8.5)
    ax3.set_title("TP2 Funcional (gem5 Ruby, O3)")
    ax3.set_ylim(0, 0.62)
    ax3.grid(axis="y", linestyle="--", alpha=0.4)
    ax3.legend(frameon=False, fontsize=8, loc="upper left")

    fig.suptitle(
        "Comparativo de IPC (LRU base vs. Treasure) por etapa (*PARSEC usa IPC agregado)",
        y=1.03,
        fontsize=11,
    )
    save_fig(fig, "comparativo_ipc_tp1_tp2")


def main() -> None:
    tp1_deltas, tp1_cands = load_tp1_deltas()
    ruby = json.loads(RUBY_JSON.read_text(encoding="utf-8"))
    plot_ipc_delta(tp1_deltas, ruby)
    plot_ipc_absoluto(ruby)
    plot_hits_and_mitigation(tp1_cands, ruby)
    print(f"Figuras comparativas geradas em {OUT_DIR}")


if __name__ == "__main__":
    main()

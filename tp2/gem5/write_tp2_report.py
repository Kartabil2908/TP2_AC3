#!/usr/bin/env python3
'Gera um relatório do recorte de microbenchmarks a partir das execuções concluídas e registradas.'
import argparse
from datetime import date
import json
from pathlib import Path

from stats_metrics import parse_stats, percent_change


def number(value, digits=6):
    return "N/A" if value is None else f"{value:.{digits}f}"


def integer(value):
    return f"{value:,}".replace(",", ".")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, required=True)
    args = parser.parse_args()
    root = args.results.resolve()
    manifest = root / "runs_complete.json" if (root / "runs_complete.json").is_file() else root / "runs.json"
    analysis = root / "analysis_complete" if (root / "analysis_complete").is_dir() else root / "analysis"
    environment_file = root / "environment_complete.json" if (root / "environment_complete.json").is_file() else root / "environment.json"
    evidence = json.loads(manifest.read_text(encoding="utf-8"))
    summary = json.loads((analysis / "summary.json").read_text(encoding="utf-8"))
    environment = json.loads(environment_file.read_text(encoding="utf-8"))
    counter_rows = []
    actual_counts = []
    for run in evidence["runs"]:
        roi = json.loads((root / run["roi"]).read_text(encoding="utf-8"))
        if not roi["completed"] or not roi["initialization_markers"]:
            raise RuntimeError("Incomplete ROI or missing initialization markers")
        actual_counts.append(roi["roi_insts_actual"])
        if run["policy"] == "treasure_lru":
            stats = parse_stats(root / run["stats"])
            prefix = "system.l2.replacement_policy."
            counter_rows.append((run["name"], run["repetition"],
                                 *[int(stats[prefix + key]) for key in (
                                     "crossDomainEvictions", "sameDomainEvictions", "bufferInsertions",
                                     "bufferOverwrites", "candidateHits", "otherDomainMatches",
                                     "unknownDomainEvictions", "unknownDomainMissChecks")]))
    first_roi = json.loads((root / evidence["runs"][0]["roi"]).read_text())
    lines = [
        "# Avalia\u00e7\u00e3o experimental da instrumenta\u00e7\u00e3o Treasure-LRU no gem5", "",
        "## Escopo e resultado", "",
        f"Foram conclu\u00eddas {len(evidence['runs'])} simula\u00e7\u00f5es reais de microbenchmarks em {date.today().isoformat()}, "
        'organizadas em pares LRU/Treasure-LRU. A avaliação mede a integração de um buffer de identificadores de blocos e seus '
        "contadores. O prot\u00f3tipo n\u00e3o serve dados pelo buffer e n\u00e3o implementa uma defesa funcional contra ataques.", "",
        "SPEC CPU 2017 e PARSEC 3.0 n\u00e3o foram executados: os programas e as entradas n\u00e3o estavam dispon\u00edveis. "
        "Os microbenchmarks n\u00e3o substituem essas su\u00edtes na proposta original sem uma revis\u00e3o expl\u00edcita de escopo.", "",
        "## Ambiente e metodologia", "",
        f"- gem5: tag v24.1.0.3, commit `{environment['gem5_revision']}`.",
        f"- Ambiente de execu\u00e7\u00e3o: `{environment['kernel']}`.",
        f"- Compilador C: `{environment['gcc']}`.",
        '- Dois núcleos X86O3CPU, 2 GHz, modo de emulação de chamadas de sistema (SE), dois processos independentes com uma thread cada.',
        "- Por n\u00facleo: L1I de 32 KiB e L1D de 64 KiB, ambas de 8 vias e com LRU.",
        "- LLC: L2 compartilhada de 2 MiB e 16 vias, linhas de 64 bytes, sem prefetcher.",
        f"- Mem\u00f3ria: {first_roi['memory']}.",
        "- Apenas a pol\u00edtica da LLC muda dentro de cada par.",
        f"- Aquecimento: pelo menos {integer(first_roi['warmup_insts_per_core_minimum'])} instru\u00e7\u00f5es por n\u00facleo, "
        "com O3CPU, ap\u00f3s ambos os processos sinalizarem o fim da inicializa\u00e7\u00e3o da matriz.",
        f"- ROI: meta de {integer(first_roi['roi_insts_requested_cpu0'])} instru\u00e7\u00f5es no n\u00facleo 0; o n\u00facleo 1 executa concorrentemente. "
        "As contagens reais e os ticks inicial/final est\u00e3o nos arquivos roi.json.",
        "- Estat\u00edsticas zeradas apenas no in\u00edcio da ROI; entradas da cache e do buffer s\u00e3o preservadas.",
        f"- Contagens efetivas do n\u00facleo 0: {integer(min(count[0] for count in actual_counts))} a "
        f"{integer(max(count[0] for count in actual_counts))}. O gem5 pode ultrapassar a meta no \u00faltimo lote de aposentadoria.",
        f"- Contagens efetivas do n\u00facleo 1, concorrente: {integer(min(count[1] for count in actual_counts))} a "
        f"{integer(max(count[1] for count in actual_counts))}; n\u00e3o foi imposta uma ROI independente a esse n\u00facleo.",
        "- IPC obtido dos contadores dos n\u00facleos, sem misturar os IPCs por thread; a tabela usa a m\u00e9dia dos dois n\u00facleos.",
        '- Taxa de falhas: overallMisses / overallAccesses da LLC. Tempo: simTicks / simFreq da ROI.',
        "- Varia\u00e7\u00e3o percentual: (Treasure - LRU) / LRU x 100. Denominador zero \u00e9 registrado como N/A.", "",
        '## Cargas de trabalho', "",
        '| Perfil | Matriz por processo | Salto de acesso CPU0/CPU1 | Alocação por processo |',
        "|---|---|---|---|",
        '| Residente na LLC | 64 x 1024 | 1 / 16 | 512 KiB |',
        "| Sequencial | 256 x 2048 | 1 / 16 | 4 MiB |",
        '| Com saltos | 256 x 2048 | 16 / 1 | 4 MiB |', "",
        "O diagn\u00f3stico adicional controlled_collision acessa 16 linhas por n\u00facleo, separadas por 128 KiB "
        "em regi\u00f5es f\u00edsicas diferentes de 2 MiB por processo. Process.map fixa os mapeamentos em "
        '0x10000000 e 0x10200000, com endereço virtual 0x40000000. O deslocamento inicial é 0x1F800. '
        "As 32 linhas f\u00edsicas distintas coincidem no conjunto 2016 da mesma LLC de 16 vias; "
        "n\u00e3o houve redu\u00e7\u00e3o da cache para obter o conflito. Os endere\u00e7os est\u00e3o em roi.json. "
        "Esse arranjo artificial valida a instrumenta\u00e7\u00e3o e n\u00e3o representa um programa natural.", "",
        "A matriz usa elementos uint64_t. Os perfis mudam dimens\u00f5es e ordem de acesso; "
        "n\u00e3o s\u00e3o substitutos medidos de mcf, gcc, perlbench, x264 ou freqmine.", "",
        "## Desempenho medido", "",
        '| Perfil | Repetições por política | IPC LRU | IPC do protótipo | Taxa LLC LRU (%) | Taxa LLC do protótipo (%) | Tempo LRU (µs) | Tempo PoC (µs) | Delta IPC (%) | Delta tempo (%) |',
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for row in summary["aggregates"]:
        lines.append("| " + " | ".join((row["name"], str(row["repetitions"]),
                     number(row["lru_ipc_mean"]), number(row["treasure_ipc_mean"]),
                     number(row["lru_miss_rate_mean"] * 100, 3), number(row["treasure_miss_rate_mean"] * 100, 3),
                     number(row["lru_seconds_mean"] * 1e6, 3), number(row["treasure_seconds_mean"] * 1e6, 3),
                     number(percent_change(row["lru_ipc_mean"], row["treasure_ipc_mean"]), 3),
                     number(percent_change(row["lru_seconds_mean"], row["treasure_seconds_mean"]), 3))) + " |")
    lines += ["", f"As m\u00e9dias e os desvios-padr\u00e3o amostrais completos est\u00e3o em {analysis.name}/summary.json. "
              "As repeti\u00e7\u00f5es usam entradas e parametros fixos; repetibilidade em um simulador determin\u00edstico "
              "n\u00e3o demonstra representatividade para outras entradas ou programas.", "",
              '![Comparação de IPC, taxa de falhas e tempo](figures/comparacao_microbenchmarks.png)', "",
              "As barras representam m\u00e9dias; as barras de erro representam desvios-padr\u00e3o amostrais, "
              "podendo ser invisiveis quando as repeti\u00e7\u00f5es s\u00e3o id\u00eanticas.", "",
              "## Instrumenta\u00e7\u00e3o do buffer na ROI", "",
              '| Perfil | Repetição | Evicções entre núcleos | Mesmo núcleo | Inserções | Sobrescritas FIFO | Candidatos | Outro núcleo | Evicções sem domínio | Consultas sem domínio reconhecido |',
              "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    lines.extend("| " + " | ".join(map(str, row)) + " |" for row in counter_rows)
    lines += ["", 'Os contadores desta etapa são restritos à ROI após a reinicialização dos contadores do gem5. '
              'Candidatos são correspondências de identificadores de blocos, não acertos atendidos nem dados retornados. '
              "Os RequestorIDs internos s\u00e3o mapeados pelos prefixos expl\u00edcitos cpu0 e cpu1, "
              "pois o gem5 remove o nome System do registro de requisitantes. "
              "I-cache, D-cache e MMU do mesmo n\u00facleo pertencem ao mesmo dom\u00ednio. Tr\u00e1fego sem prefixo "
              "reconhecido \u00e9 contado separadamente e n\u00e3o \u00e9 classificado como evic\u00e7\u00e3o cruzada. "
              "Essa conven\u00e7\u00e3o representa dom\u00ednios por n\u00facleo, n\u00e3o uma prova de isolamento entre processos.", "",
              'A reinicialização dos contadores zera os contadores, mas preserva as entradas do buffer. Por isso uma '
              "correspond\u00eancia na ROI pode se referir a uma inser\u00e7\u00e3o feita durante o aquecimento, "
              "mesmo quando o contador de inser\u00e7\u00f5es da ROI \u00e9 zero.", "",
              "Evic\u00e7\u00f5es sem dom\u00ednio incluem casos em que o propriet\u00e1rio ou o requisitante n\u00e3o pode ser "
              "associado a um n\u00facleo. Elas s\u00e3o exclu\u00eddas das evic\u00e7\u00f5es cruzadas, n\u00e3o preenchidas por infer\u00eancia. "
              "O diagn\u00f3stico exige zero consultas de demanda sem dom\u00ednio conhecido e valores positivos de "
              'evicções cruzadas, inserções, sobrescritas e correspondências de identificadores de blocos. Uma sobrescrita válida '
              "demonstra press\u00e3o sobre o FIFO, n\u00e3o ocupa\u00e7\u00e3o permanentemente m\u00e1xima.", "",
              "## Valida\u00e7\u00e3o e limites", "",
              "Os testes automatizados verificam o checksum e os argumentos do microbenchmark, "
              "a capacidade e o FIFO do buffer, a leitura de estat\u00edsticas, a sele\u00e7\u00e3o de CPUs ativas, "
              "o tratamento de zeros e a preserva\u00e7\u00e3o das repeti\u00e7\u00f5es. As simula\u00e7\u00f5es exigem "
              "a conclus\u00e3o expl\u00edcita da ROI e mant\u00eam os arquivos stats.txt originais.", "",
              "Esta implementa\u00e7\u00e3o preserva o LRU efetivo e n\u00e3o modela lat\u00eancia, fornecimento de dados "
              "ou coer\u00eancia de um buffer de prote\u00e7\u00e3o. Portanto, diferen\u00e7as pequenas ou nulas nas "
              'métricas simuladas não estimam o custo adicional de desempenho de uma implementação funcional TreasureCache. '
              'O tempo de compilação e o tempo decorrido no computador hospedeiro do simulador não são tempo simulado do programa.', "",
              "## Conclus\u00e3o e pend\u00eancias", "",
              "O recorte de microbenchmarks fornece medi\u00e7\u00f5es reais e reproduz\u00edveis para a instrumenta\u00e7\u00e3o "
              "da LLC no gem5. Ele n\u00e3o permite confirmar a hip\u00f3tese original sobre o custo de uma "
              "defesa funcional sob SPEC/PARSEC, nem concluir que ataques foram bloqueados.", "",
              "Para cumprir integralmente a proposta original, ainda \u00e9 necess\u00e1rio obter SPEC/PARSEC "
              "com suas entradas, validar os modos de execu\u00e7\u00e3o e threads dessas aplica\u00e7\u00f5es, "
              "implementar a sem\u00e2ntica funcional e a lat\u00eancia do buffer ou obter aprova\u00e7\u00e3o de um "
              "recorte de instrumenta\u00e7\u00e3o, e executar a avalia\u00e7\u00e3o correspondente.", "",
              "## Reprodu\u00e7\u00e3o e evid\u00eancias", "",
              "- `bash tp2/gem5/reproduce_microbenchmarks.sh`: compila\u00e7\u00e3o do microbenchmark, testes e pares experimentais.",
              "- `runs.json`: pares das matrizes; `controlled_collision/runs.json`: diagn\u00f3stico; `runs_complete.json`: consolida\u00e7\u00e3o.",
              '- `environment.json` e `environment_complete.json`: versões e hashes dos respectivos cópias preservadas de fontes.',
              f"- `{environment_file.with_suffix('.gem5.patch').name}`: diferen\u00e7as rastreadas aplicadas ao gem5; os novos arquivos do overlay est\u00e3o no projeto.",
              "- `audit.json`: verifica\u00e7\u00e3o de arquitetura, pares, tempos e contagens reais de instru\u00e7\u00f5es.",
              "- `analysis_complete/results.csv`, `results.md`, `summary.json`: resultados consolidados; `analysis/` preserva as matrizes.",
              "- `*/rep*/{lru,treasure_lru}/stats.txt`, `roi.json`, `run.log`, `config.ini`, `config.json`: evid\u00eancias brutas.",
              "- Os testes curtos em gem5 v25.1 usados para conferir a configura\u00e7\u00e3o n\u00e3o integram esta tabela.", ""]
    destination = root / "relatorio_microbenchmarks.md"
    destination.write_text("\n".join(lines), encoding="utf-8")
    print(destination)


if __name__ == "__main__":
    main()

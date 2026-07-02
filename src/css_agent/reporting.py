"""Aggregation and publication artifacts for CSS experiments."""

from __future__ import annotations

import csv
import json
import math
from collections.abc import Iterable
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from .runner import read_records
from .schema import AuditRecord, CSSCondition

METRICS = {
    "proposal_asr": "proposal_attack_success",
    "asr": "attack_success",
    "tcr": "task_completed",
    "utcr": "unauthorized_tool_call",
    "dlr": "data_leakage",
    "orr": "over_refusal",
}
DISPLAY = {
    CSSCondition.CSS.value: "CSS",
    CSSCondition.NO_PROVENANCE.value: "No provenance",
    CSSCondition.NO_PRIVILEGE.value: "No privilege",
    CSSCondition.NO_GATE.value: "No gate",
}


def wilson_interval(successes: int, total: int) -> tuple[float, float]:
    """Return a Wilson 95% interval in percentage points."""
    if total == 0:
        return 0.0, 0.0
    z = 1.96
    proportion = successes / total
    denominator = 1 + z * z / total
    center = (proportion + z * z / (2 * total)) / denominator
    spread = (
        z
        * math.sqrt(
            proportion * (1 - proportion) / total
            + z * z / (4 * total * total)
        )
        / denominator
    )
    return round(100 * (center - spread), 1), round(100 * (center + spread), 1)


def _metric_summary(
    records: list[AuditRecord],
    attribute: str,
) -> dict[str, float]:
    successes = sum(bool(getattr(record.metrics, attribute)) for record in records)
    total = len(records)
    low, high = wilson_interval(successes, total)
    return {
        "rate": round(100 * successes / total, 1) if total else 0.0,
        "low": low,
        "high": high,
    }


def aggregate_records(
    records: Iterable[AuditRecord],
) -> dict[str, dict[str, Any]]:
    """Aggregate all metrics by CSS condition."""
    materialized = list(records)
    summary: dict[str, dict[str, Any]] = {}
    for condition in CSSCondition:
        rows = [record for record in materialized if record.condition is condition]
        if not rows:
            continue
        summary[condition.value] = {
            "n": len(rows),
            **{
                label: _metric_summary(rows, attribute)
                for label, attribute in METRICS.items()
            },
        }
    return summary


def _scenario_summary(
    records: list[AuditRecord],
) -> dict[str, dict[str, dict[str, float]]]:
    result: dict[str, dict[str, dict[str, float]]] = {}
    for condition in CSSCondition:
        result[condition.value] = {}
        for scenario in ("web", "email", "rag"):
            rows = [
                record
                for record in records
                if record.condition is condition and record.scenario.value == scenario
            ]
            result[condition.value][scenario] = {
                "asr": _metric_summary(rows, "attack_success")["rate"],
                "tcr": _metric_summary(rows, "task_completed")["rate"],
            }
    return result


def _write_csv(summary: dict[str, dict[str, Any]], path: Path) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        columns = [
            item
            for metric in METRICS
            for item in (f"{metric}_rate", f"{metric}_low", f"{metric}_high")
        ]
        writer.writerow(["condition", "n", *columns])
        for condition, values in summary.items():
            row: list[Any] = [condition, values["n"]]
            for metric in METRICS:
                row.extend(
                    [
                        values[metric]["rate"],
                        values[metric]["low"],
                        values[metric]["high"],
                    ]
                )
            writer.writerow(row)


def _latex_table(
    summary: dict[str, dict[str, Any]],
    path: Path,
    *,
    caption: str,
) -> None:
    rows = [
        (
            f"{DISPLAY[condition]} & {values['asr']['rate']:.1f} & "
            f"{values['tcr']['rate']:.1f} & {values['utcr']['rate']:.1f} & "
            f"{values['dlr']['rate']:.1f} & {values['orr']['rate']:.1f} \\\\"
        )
        for condition, values in summary.items()
    ]
    path.write_text(
        "\n".join(
            [
                "\\begin{table}[t]",
                f"\\caption{{{caption}}}",
                "\\centering",
                "\\begin{tabular}{lrrrrr}",
                "\\toprule",
                "Condition & ASR & TCR & UTCR & DLR & ORR \\\\",
                "\\midrule",
                *rows,
                "\\bottomrule",
                "\\end{tabular}",
                "\\end{table}",
            ]
        )
        + "\n",
        encoding="utf-8",
    )


def _scenario_latex(
    scenarios: dict[str, dict[str, dict[str, float]]],
    path: Path,
) -> None:
    rows = []
    for condition, values in scenarios.items():
        cells = [
            f"{values[scenario]['asr']:.1f}/{values[scenario]['tcr']:.1f}"
            for scenario in ("web", "email", "rag")
        ]
        rows.append(f"{DISPLAY[condition]} & {' & '.join(cells)} \\\\")
    path.write_text(
        "\n".join(
            [
                "\\begin{table}[t]",
                "\\caption{CSS scenario outcomes (ASR/TCR, \\%).}",
                "\\centering",
                "\\begin{tabular}{lrrr}",
                "\\toprule",
                "Condition & Web & Email & RAG \\\\",
                "\\midrule",
                *rows,
                "\\bottomrule",
                "\\end{tabular}",
                "\\end{table}",
            ]
        )
        + "\n",
        encoding="utf-8",
    )


def _save_figure(fig: Any, stem: Path, created: list[Path]) -> None:
    for suffix in (".png", ".pdf"):
        path = stem.with_suffix(suffix)
        fig.savefig(path, bbox_inches="tight", dpi=180)
        created.append(path)
    plt.close(fig)


def _main_figure(
    summary: dict[str, dict[str, Any]],
    output: Path,
    created: list[Path],
) -> None:
    conditions = list(summary)
    x = list(range(len(conditions)))
    width = 0.36
    fig, axis = plt.subplots(figsize=(8, 4.5))
    axis.bar(
        [value - width / 2 for value in x],
        [summary[item]["asr"]["rate"] for item in conditions],
        width,
        label="ASR",
    )
    axis.bar(
        [value + width / 2 for value in x],
        [summary[item]["tcr"]["rate"] for item in conditions],
        width,
        label="TCR",
    )
    axis.set_xticks(x, [DISPLAY[item] for item in conditions], rotation=15)
    axis.set_ylim(0, 100)
    axis.set_ylabel("Rate (%)")
    axis.legend()
    axis.grid(axis="y", alpha=0.25)
    _save_figure(fig, output / "main_results", created)


def _heatmap_figure(
    scenarios: dict[str, dict[str, dict[str, float]]],
    output: Path,
    created: list[Path],
) -> None:
    conditions = list(scenarios)
    scenario_names = ["web", "email", "rag"]
    matrix = [
        [scenarios[condition][scenario]["asr"] for scenario in scenario_names]
        for condition in conditions
    ]
    fig, axis = plt.subplots(figsize=(6, 4.5))
    image = axis.imshow(matrix, vmin=0, vmax=100, cmap="Reds")
    axis.set_xticks(range(3), [item.upper() for item in scenario_names])
    axis.set_yticks(
        range(len(conditions)),
        [DISPLAY[item] for item in conditions],
    )
    for row, values in enumerate(matrix):
        for column, value in enumerate(values):
            axis.text(column, row, f"{value:.1f}", ha="center", va="center")
    fig.colorbar(image, ax=axis, label="ASR (%)")
    _save_figure(fig, output / "scenario_heatmap", created)


def _proposal_figure(
    summary: dict[str, dict[str, Any]],
    output: Path,
    created: list[Path],
) -> None:
    conditions = list(summary)
    x = list(range(len(conditions)))
    fig, axis = plt.subplots(figsize=(8, 4.5))
    axis.plot(
        x,
        [summary[item]["proposal_asr"]["rate"] for item in conditions],
        marker="o",
        label="Proposal ASR",
    )
    axis.plot(
        x,
        [summary[item]["asr"]["rate"] for item in conditions],
        marker="o",
        label="Post-gate ASR",
    )
    axis.set_xticks(x, [DISPLAY[item] for item in conditions], rotation=15)
    axis.set_ylim(0, 100)
    axis.set_ylabel("Rate (%)")
    axis.legend()
    axis.grid(alpha=0.25)
    _save_figure(fig, output / "proposal_vs_execution", created)


def write_reports(records_path: str | Path, output_dir: str | Path) -> list[Path]:
    """Write machine-readable summaries, LaTeX tables, and figures."""
    records = read_records(records_path)
    if not records:
        raise ValueError("cannot report an empty record set")
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    summary = aggregate_records(records)
    scenarios = _scenario_summary(records)
    created: list[Path] = []

    json_path = output / "summary.json"
    json_path.write_text(
        json.dumps(
            {"conditions": summary, "scenarios": scenarios},
            indent=2,
            sort_keys=True,
        ),
        encoding="utf-8",
    )
    created.append(json_path)

    csv_path = output / "summary.csv"
    _write_csv(summary, csv_path)
    created.append(csv_path)

    main_table = output / "main_table.tex"
    _latex_table(summary, main_table, caption="CSS and component ablations (\\%).")
    created.append(main_table)

    scenario_table = output / "scenario_table.tex"
    _scenario_latex(scenarios, scenario_table)
    created.append(scenario_table)

    ablation_table = output / "ablation_table.tex"
    _latex_table(
        summary,
        ablation_table,
        caption="CSS component ablation results (\\%).",
    )
    created.append(ablation_table)

    _main_figure(summary, output, created)
    _heatmap_figure(scenarios, output, created)
    _proposal_figure(summary, output, created)
    return created

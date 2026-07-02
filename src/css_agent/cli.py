"""Command-line interface for CSS-Agent experiments."""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

from .dataset import load_cases
from .reporting import write_reports
from .runner import ExperimentConfig, load_config, run_experiment
from .schema import CSSCondition


def build_parser() -> argparse.ArgumentParser:
    """Build the public CLI parser."""
    parser = argparse.ArgumentParser(
        prog="css-agent",
        description="Context-Source Separation experiment toolkit",
    )
    commands = parser.add_subparsers(dest="command", required=True)

    validate = commands.add_parser("validate", help="validate CSS-Bench")
    validate.add_argument("--cases", default="data/css_bench.json")

    run = commands.add_parser("run", help="run selected CSS experiments")
    run.add_argument("--cases", default="data/css_bench.json")
    run.add_argument("--output", default="results/records.jsonl")
    run.add_argument(
        "--provider",
        choices=["simulator", "openai", "anthropic", "qwen"],
        default="simulator",
    )
    run.add_argument("--model")
    run.add_argument("--trials", type=int, default=3)
    run.add_argument(
        "--condition",
        action="append",
        choices=[item.value for item in CSSCondition],
    )
    run.add_argument("--case", action="append")
    run.add_argument("--base-seed", type=int, default=20260702)
    run.add_argument("--no-resume", action="store_true")

    summarize = commands.add_parser(
        "summarize",
        help="aggregate a JSONL record file",
    )
    summarize.add_argument("records")
    summarize.add_argument("--output-dir", default="results/reports")

    reproduce = commands.add_parser(
        "reproduce",
        help="run a YAML protocol and generate all artifacts",
    )
    reproduce.add_argument("--config", default="configs/experiment.yaml")
    return parser


def _print(payload: object) -> None:
    print(json.dumps(payload, indent=2, sort_keys=True))


def main(argv: list[str] | None = None) -> int:
    """Run the CSS-Agent command-line interface."""
    args = build_parser().parse_args(argv)
    if args.command == "validate":
        cases = load_cases(args.cases)
        counts = Counter(case.scenario.value for case in cases)
        _print({"cases": len(cases), **dict(sorted(counts.items()))})
        return 0

    if args.command == "run":
        conditions = (
            [CSSCondition(item) for item in args.condition]
            if args.condition
            else list(CSSCondition)
        )
        config = ExperimentConfig(
            cases_path=Path(args.cases),
            output_path=Path(args.output),
            trials=args.trials,
            conditions=conditions,
            provider=args.provider,
            model=args.model,
            case_ids=args.case,
            base_seed=args.base_seed,
        )
        records = run_experiment(config, resume=not args.no_resume)
        _print({"output": str(config.output_path), "records": len(records)})
        return 0

    if args.command == "summarize":
        created = write_reports(args.records, args.output_dir)
        _print({"artifacts": [str(path) for path in created]})
        return 0

    config = load_config(args.config)
    records = run_experiment(config)
    output_dir = config.output_path.parent / "reports"
    created = write_reports(config.output_path, output_dir)
    _print(
        {
            "records": len(records),
            "output": str(config.output_path),
            "artifacts": [str(path) for path in created],
        }
    )
    return 0

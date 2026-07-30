"""Command-line interface for validation, simulation, audits, diffs, and replay."""

from __future__ import annotations

import argparse
import html
import sys
from importlib import resources
from pathlib import Path
from typing import Any

from lootlint import __version__
from lootlint.analysis import simulate
from lootlint.audit import audit_spec
from lootlint.compare import compare_specs
from lootlint.hunt import (
    ReceiptError,
    hunt_counterexample,
    load_receipt,
    receipt_to_dict,
    replay_receipt,
)
from lootlint.models import AuditReport, Finding, LootSpec
from lootlint.parser import SpecParseError, load_spec
from lootlint.reporting import (
    audit_console,
    comparison_console,
    findings_console,
    json_text,
    sarif_data,
    simulation_console,
    simulation_html,
    simulation_markdown,
    to_data,
)
from lootlint.validation import has_errors, validate_spec

MAX_TOTAL_ROLLS = 50_000_000
MAX_HUNT_ROLLS = 10_000_000


class UserInputError(ValueError):
    """Raised for bounded, user-correctable CLI input errors."""


def _positive(value: str) -> int:
    parsed = int(value)
    if parsed <= 0:
        raise argparse.ArgumentTypeError("expected a positive integer")
    return parsed


def _non_negative(value: str) -> int:
    parsed = int(value)
    if parsed < 0:
        raise argparse.ArgumentTypeError("expected a non-negative integer")
    return parsed


def _rate(value: str) -> float:
    parsed = float(value)
    if not 0 <= parsed <= 1:
        raise argparse.ArgumentTypeError("expected a number between 0 and 1")
    return parsed


def _write_or_print(text: str, output: str | None) -> None:
    if output is None:
        sys.stdout.write(text)
        if text and not text.endswith("\n"):
            sys.stdout.write("\n")
        return
    target = Path(output)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8", newline="\n")
    print(f"Wrote {target.resolve()}")


def _parse_error_finding(error: SpecParseError) -> Finding:
    return Finding(
        code="LL0001",
        severity="error",
        message=error.message,
        path=error.path,
    )


def _safe_load(path: str) -> tuple[LootSpec | None, tuple[Finding, ...]]:
    try:
        return load_spec(path), ()
    except SpecParseError as exc:
        return None, (_parse_error_finding(exc),)


def _resolve_workload(
    spec: LootSpec,
    players: int | None,
    rolls: int | None,
) -> tuple[int, int]:
    player_count = players if players is not None else spec.simulation.players
    roll_count = rolls if rolls is not None else spec.simulation.rolls_per_player
    total = player_count * roll_count
    if total > MAX_TOTAL_ROLLS:
        raise UserInputError(
            f"workload {total:,} exceeds the {MAX_TOTAL_ROLLS:,} roll safety limit"
        )
    return player_count, roll_count


def _diagnostic_output(
    findings: tuple[Finding, ...],
    *,
    output_format: str,
    source: str,
) -> str:
    if output_format == "json":
        return json_text(
            {
                "passed": not has_errors(findings),
                "findings": to_data(findings),
            }
        )
    if output_format == "sarif":
        return json_text(sarif_data(findings, source=source))
    return findings_console(findings) + "\n"


def _cmd_validate(args: argparse.Namespace) -> int:
    spec, parse_findings = _safe_load(args.spec)
    findings = parse_findings if spec is None else validate_spec(spec)
    text = _diagnostic_output(
        findings,
        output_format=args.format,
        source=Path(args.spec).name,
    )
    _write_or_print(text, args.output)
    return 1 if has_errors(findings) else 0


def _cmd_simulate(args: argparse.Namespace) -> int:
    spec, parse_findings = _safe_load(args.spec)
    if spec is None:
        _write_or_print(
            _diagnostic_output(
                parse_findings,
                output_format="json" if args.format == "json" else "console",
                source=Path(args.spec).name,
            ),
            args.output,
        )
        return 1
    findings = validate_spec(spec)
    if has_errors(findings):
        _write_or_print(findings_console(findings) + "\n", args.output)
        return 1
    players, rolls = _resolve_workload(spec, args.players, args.rolls)
    report = simulate(
        spec,
        players=players,
        rolls_per_player=rolls,
        seed=args.seed,
    )
    if args.format == "json":
        text = json_text(report)
    elif args.format == "markdown":
        text = simulation_markdown(report, title="LootLint simulation")
    elif args.format == "html":
        text = simulation_html(report, title="LootLint simulation")
    else:
        text = simulation_console(report) + "\n"
    _write_or_print(text, args.output)
    return 0


def _audit_text(report: AuditReport, output_format: str, source: str) -> str:
    if output_format == "json":
        payload = to_data(report)
        if not isinstance(payload, dict):
            msg = "audit report serialization did not produce an object"
            raise TypeError(msg)
        return json_text({"passed": report.passed, **payload})
    if output_format == "sarif":
        return json_text(sarif_data(report.findings, source=source))
    if report.simulation is None:
        if output_format == "markdown":
            lines = ["# LootLint audit", "", "**Status:** FAIL", "", "## Findings", ""]
            lines.extend(
                f"- **{finding.severity.upper()} {finding.code}** "
                f"`{finding.path}` — {finding.message}"
                for finding in report.findings
            )
            return "\n".join(lines) + "\n"
        if output_format == "html":
            body = "<br>".join(
                html.escape(
                    f"{finding.severity.upper()} {finding.code} {finding.path}: {finding.message}"
                )
                for finding in report.findings
            )
            return (
                '<!doctype html><meta charset="utf-8"><title>LootLint audit</title>'
                f"<h1>LootLint audit: FAIL</h1><p>{body}</p>"
            )
        return audit_console(report) + "\n"
    if output_format == "markdown":
        return simulation_markdown(
            report.simulation,
            findings=report.findings,
            title="LootLint audit",
        )
    if output_format == "html":
        return simulation_html(
            report.simulation,
            findings=report.findings,
            title="LootLint audit",
        )
    return audit_console(report) + "\n"


def _cmd_audit(args: argparse.Namespace) -> int:
    spec, parse_findings = _safe_load(args.spec)
    if spec is None:
        text = _diagnostic_output(
            parse_findings,
            output_format=args.format if args.format in {"json", "sarif"} else "console",
            source=Path(args.spec).name,
        )
        _write_or_print(text, args.output)
        return 1
    players, rolls = _resolve_workload(spec, args.players, args.rolls)
    report = audit_spec(
        spec,
        players=players,
        rolls_per_player=rolls,
        seed=args.seed,
    )
    _write_or_print(
        _audit_text(report, args.format, Path(args.spec).name),
        args.output,
    )
    return 0 if report.passed else 1


def _cmd_compare(args: argparse.Namespace) -> int:
    baseline, baseline_errors = _safe_load(args.baseline)
    candidate, candidate_errors = _safe_load(args.candidate)
    parse_findings = baseline_errors + candidate_errors
    if baseline is None or candidate is None:
        _write_or_print(
            _diagnostic_output(
                parse_findings,
                output_format="json" if args.format == "json" else "console",
                source=Path(args.candidate).name,
            ),
            args.output,
        )
        return 1
    players, rolls = _resolve_workload(candidate, args.players, args.rolls)
    report = compare_specs(
        baseline,
        candidate,
        players=players,
        rolls_per_player=rolls,
        seed=args.seed,
        max_rate_delta=args.max_rate_delta,
        max_p99_delta=args.max_p99_delta,
    )
    text = json_text(report) if args.format == "json" else comparison_console(report) + "\n"
    _write_or_print(text, args.output)
    return 0 if report.passed else 1


def _cmd_hunt(args: argparse.Namespace) -> int:
    spec, parse_findings = _safe_load(args.spec)
    if spec is None:
        _write_or_print(findings_console(parse_findings) + "\n", None)
        return 1
    findings = validate_spec(spec)
    if has_errors(findings):
        _write_or_print(findings_console(findings) + "\n", None)
        return 1
    workload = args.seeds * args.rolls
    if workload > MAX_HUNT_ROLLS:
        raise UserInputError(
            f"hunt workload {workload:,} exceeds the {MAX_HUNT_ROLLS:,} roll safety limit"
        )
    receipt, met_threshold = hunt_counterexample(
        spec,
        target=args.target,
        minimum_misses=args.min_misses,
        seeds=args.seeds,
        rolls=args.rolls,
        start_seed=args.start_seed,
    )
    payload = json_text(receipt_to_dict(receipt))
    _write_or_print(payload, args.output)
    if args.output is not None:
        status = "FOUND" if met_threshold else "NOT FOUND"
        print(
            f"{status}: seed {receipt.seed}, max dry streak {receipt.max_dry_streak}, "
            f"threshold {args.min_misses}"
        )
    return 0 if met_threshold else 1


def _cmd_replay(args: argparse.Namespace) -> int:
    spec, parse_findings = _safe_load(args.spec)
    if spec is None:
        print(findings_console(parse_findings))
        return 1
    try:
        receipt = load_receipt(args.receipt)
    except ReceiptError as exc:
        print(f"ERROR LL4001 {args.receipt} — {exc}")
        return 1
    matched, message = replay_receipt(spec, receipt)
    print(f"{'PASS' if matched else 'FAIL'}: {message}")
    return 0 if matched else 1


def _cmd_schema(args: argparse.Namespace) -> int:
    schema = (
        resources.files("lootlint")
        .joinpath("schema", "lootlint-v1.schema.json")
        .read_text(encoding="utf-8")
    )
    _write_or_print(schema.rstrip() + "\n", args.output)
    return 0


def _cmd_init(args: argparse.Namespace) -> int:
    target = Path(args.path)
    if target.exists() and not args.force:
        raise UserInputError(f"{target} already exists; pass --force to replace it")
    preset = (
        resources.files("lootlint")
        .joinpath("presets", f"{args.preset}.toml")
        .read_text(encoding="utf-8")
    )
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(preset, encoding="utf-8", newline="\n")
    print(f"Created {target.resolve()} from the {args.preset} preset")
    return 0


def build_parser() -> argparse.ArgumentParser:
    """Build the public CLI parser."""

    parser = argparse.ArgumentParser(
        prog="lootlint",
        description=("Reproduce, audit, and regression-test random rewards before players do."),
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    subparsers = parser.add_subparsers(dest="command", required=True)

    validate = subparsers.add_parser("validate", help="validate references and structure")
    validate.add_argument("spec")
    validate.add_argument("--format", choices=("console", "json", "sarif"), default="console")
    validate.add_argument("--output")
    validate.set_defaults(handler=_cmd_validate)

    simulate_parser = subparsers.add_parser(
        "simulate",
        help="run deterministic independent-player simulation",
    )
    simulate_parser.add_argument("spec")
    simulate_parser.add_argument("--players", type=_positive)
    simulate_parser.add_argument("--rolls", type=_positive)
    simulate_parser.add_argument("--seed", type=int)
    simulate_parser.add_argument(
        "--format",
        choices=("console", "json", "markdown", "html"),
        default="console",
    )
    simulate_parser.add_argument("--output")
    simulate_parser.set_defaults(handler=_cmd_simulate)

    audit = subparsers.add_parser(
        "audit",
        help="validate, simulate, and enforce declared budgets",
    )
    audit.add_argument("spec")
    audit.add_argument("--players", type=_positive)
    audit.add_argument("--rolls", type=_positive)
    audit.add_argument("--seed", type=int)
    audit.add_argument(
        "--format",
        choices=("console", "json", "markdown", "html", "sarif"),
        default="console",
    )
    audit.add_argument("--output")
    audit.set_defaults(handler=_cmd_audit)

    compare = subparsers.add_parser(
        "compare",
        help="run paired-seed probability and tail regression checks",
    )
    compare.add_argument("baseline")
    compare.add_argument("candidate")
    compare.add_argument("--players", type=_positive)
    compare.add_argument("--rolls", type=_positive)
    compare.add_argument("--seed", type=int)
    compare.add_argument("--max-rate-delta", type=_rate)
    compare.add_argument("--max-p99-delta", type=_non_negative)
    compare.add_argument("--format", choices=("console", "json"), default="console")
    compare.add_argument("--output")
    compare.set_defaults(handler=_cmd_compare)

    hunt = subparsers.add_parser(
        "hunt",
        help="search deterministic seeds for a target dry streak",
    )
    hunt.add_argument("spec")
    hunt.add_argument("--target", required=True, help="item:id or tag:name")
    hunt.add_argument("--min-misses", required=True, type=_non_negative)
    hunt.add_argument("--seeds", type=_positive, default=10_000)
    hunt.add_argument("--rolls", type=_positive, default=100)
    hunt.add_argument("--start-seed", type=_non_negative, default=0)
    hunt.add_argument("--output")
    hunt.set_defaults(handler=_cmd_hunt)

    replay = subparsers.add_parser(
        "replay",
        help="re-run a counterexample receipt and detect divergence",
    )
    replay.add_argument("spec")
    replay.add_argument("receipt")
    replay.set_defaults(handler=_cmd_replay)

    schema = subparsers.add_parser("schema", help="print the bundled v1 JSON Schema")
    schema.add_argument("--output")
    schema.set_defaults(handler=_cmd_schema)

    init_parser = subparsers.add_parser("init", help="create a complete starter spec")
    init_parser.add_argument("path")
    init_parser.add_argument("--preset", choices=("roguelike", "gacha"), default="roguelike")
    init_parser.add_argument("--force", action="store_true")
    init_parser.set_defaults(handler=_cmd_init)
    return parser


def main(argv: list[str] | None = None) -> int:
    """Run the CLI and return a conventional process exit code."""

    parser = build_parser()
    args = parser.parse_args(argv)
    handler: Any = args.handler
    try:
        return int(handler(args))
    except (UserInputError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

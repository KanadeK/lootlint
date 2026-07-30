"""Dependency-free console, Markdown, HTML, JSON, and SARIF rendering."""

from __future__ import annotations

import dataclasses
import html
import json
from collections.abc import Iterable
from typing import Any

from lootlint.models import (
    AuditReport,
    ComparisonReport,
    Finding,
    SimulationReport,
)


def to_data(value: object) -> object:
    """Recursively convert dataclasses to JSON-compatible values."""

    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return {
            field.name: to_data(getattr(value, field.name)) for field in dataclasses.fields(value)
        }
    if isinstance(value, dict):
        return {str(key): to_data(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [to_data(item) for item in value]
    return value


def json_text(value: object) -> str:
    """Serialize stable, human-readable UTF-8 JSON."""

    return json.dumps(to_data(value), ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def findings_console(findings: Iterable[Finding]) -> str:
    """Render one deterministic line per diagnostic."""

    lines = [
        f"{finding.severity.upper():7} {finding.code} {finding.path} — {finding.message}"
        for finding in findings
    ]
    return "\n".join(lines) if lines else "No findings."


def simulation_console(report: SimulationReport) -> str:
    """Render a compact simulation summary."""

    lines = [
        "LootLint simulation",
        f"spec: {report.spec_fingerprint}",
        (
            f"workload: {report.players} players × {report.rolls_per_player} rolls "
            f"= {report.total_rolls} (seed {report.seed})"
        ),
        "",
        "Item hit rates per roll:",
    ]
    for item_id, rate in sorted(
        report.item_hit_rates.items(),
        key=lambda item: (-item[1], item[0]),
    ):
        lines.append(f"  {item_id:<28} {rate:>9.4%}  quantity={report.item_quantities[item_id]}")
    if report.targets:
        lines.extend(["", "Expectation tails:"])
        for target in report.targets:
            lines.append(
                f"  {target.expectation:<24} hit={target.hit_rate:>8.4%} "
                f"p50/p95/p99={target.first_hit_p50}/"
                f"{target.first_hit_p95}/{target.first_hit_p99} "
                f"max-dry={target.max_dry_streak_observed}"
            )
    return "\n".join(lines)


def audit_console(report: AuditReport) -> str:
    """Render audit simulation plus pass/fail diagnostics."""

    sections = [f"LootLint audit: {'PASS' if report.passed else 'FAIL'}"]
    if report.simulation is not None:
        sections.extend(["", simulation_console(report.simulation)])
    sections.extend(["", "Findings:", findings_console(report.findings)])
    return "\n".join(sections)


def comparison_console(report: ComparisonReport) -> str:
    """Render the largest paired-seed changes and regression diagnostics."""

    lines = [
        f"LootLint compare: {'PASS' if report.passed else 'FAIL'}",
        (
            f"workload: {report.players} players × {report.rolls_per_player} rolls "
            f"(seed {report.seed})"
        ),
        "",
        "Largest item hit-rate changes:",
    ]
    for item_drift in report.item_drift[:12]:
        lines.append(
            f"  {item_drift.item:<28} {item_drift.baseline_rate:>8.4%} → "
            f"{item_drift.candidate_rate:>8.4%} ({item_drift.absolute_delta:+.4%})"
        )
    if report.target_drift:
        lines.extend(["", "Expectation tail changes:"])
        for target_drift in report.target_drift:
            lines.append(
                f"  {target_drift.expectation:<24} p99 "
                f"{target_drift.baseline_p99} → "
                f"{target_drift.candidate_p99} ({target_drift.p99_delta:+d}); "
                f"hit {target_drift.hit_rate_delta:+.4%}"
            )
    lines.extend(["", "Findings:", findings_console(report.findings)])
    return "\n".join(lines)


def simulation_markdown(
    report: SimulationReport,
    *,
    findings: Iterable[Finding] = (),
    title: str = "LootLint report",
) -> str:
    """Render a portable Markdown report suitable for CI artifacts or PRs."""

    finding_list = list(findings)
    passed = not any(finding.severity == "error" for finding in finding_list)
    lines = [
        f"# {title}",
        "",
        f"**Status:** {'PASS' if passed else 'FAIL'}",
        "",
        (
            f"`{report.players}` players × `{report.rolls_per_player}` rolls "
            f"(`{report.total_rolls}` total), seed `{report.seed}`."
        ),
        "",
        f"Specification SHA-256: `{report.spec_fingerprint}`",
        "",
        "## Player-experience tails",
        "",
        "| Expectation | Selector | Hit rate | 95% CI | p50 | p95 | p99 | Max dry |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    if report.targets:
        for target in report.targets:
            lines.append(
                f"| {target.expectation} | `{target.selector}` | "
                f"{target.hit_rate:.4%} | "
                f"{target.hit_rate_ci95_low:.4%}–"
                f"{target.hit_rate_ci95_high:.4%} | "
                f"{target.first_hit_p50} | {target.first_hit_p95} | "
                f"{target.first_hit_p99} | {target.max_dry_streak_observed} |"
            )
    else:
        lines.append("| _No configured expectations_ | — | — | — | — | — | — | — |")
    lines.extend(
        [
            "",
            "## Item rates",
            "",
            "| Item | Per-roll hit rate | Total quantity |",
            "| --- | ---: | ---: |",
        ]
    )
    for item_id, rate in sorted(
        report.item_hit_rates.items(),
        key=lambda item: (-item[1], item[0]),
    ):
        lines.append(f"| `{item_id}` | {rate:.4%} | {report.item_quantities[item_id]} |")
    lines.extend(["", "## Findings", ""])
    if finding_list:
        for finding in finding_list:
            lines.append(
                f"- **{finding.severity.upper()} {finding.code}** "
                f"`{finding.path}` — {finding.message}"
            )
    else:
        lines.append("- No findings.")
    return "\n".join(lines) + "\n"


def _metric_card(label: str, value: str, note: str) -> str:
    return (
        '<article class="metric">'
        f"<span>{html.escape(label)}</span>"
        f"<strong>{html.escape(value)}</strong>"
        f"<small>{html.escape(note)}</small>"
        "</article>"
    )


def simulation_html(
    report: SimulationReport,
    *,
    findings: Iterable[Finding] = (),
    title: str = "LootLint report",
) -> str:
    """Render a self-contained, responsive HTML evidence report."""

    finding_list = list(findings)
    passed = not any(finding.severity == "error" for finding in finding_list)
    max_rate = max(report.item_hit_rates.values(), default=1.0)
    cards = [
        _metric_card(
            "Workload",
            f"{report.total_rolls:,}",
            f"{report.players:,} players × {report.rolls_per_player} rolls",
        ),
        _metric_card("Seed", str(report.seed), "stable SplitMix64 streams"),
        _metric_card(
            "Gate",
            "PASS" if passed else "FAIL",
            f"{len(finding_list)} finding(s)",
        ),
    ]
    target_rows = []
    for target in report.targets:
        target_rows.append(
            "<tr>"
            f"<td><strong>{html.escape(target.expectation)}</strong>"
            f"<small>{html.escape(target.selector)}</small></td>"
            f"<td>{target.hit_rate:.4%}</td>"
            f"<td>{target.first_hit_p50}</td>"
            f"<td>{target.first_hit_p95}</td>"
            f"<td>{target.first_hit_p99}</td>"
            f"<td>{target.max_dry_streak_observed}</td>"
            "</tr>"
        )
    item_rows = []
    for item_id, rate in sorted(
        report.item_hit_rates.items(),
        key=lambda item: (-item[1], item[0]),
    ):
        width = 100 * rate / max_rate if max_rate else 0
        item_rows.append(
            '<div class="bar-row">'
            f"<code>{html.escape(item_id)}</code>"
            f'<div class="bar-track"><span style="width:{width:.3f}%"></span></div>'
            f"<b>{rate:.4%}</b>"
            f"<small>{report.item_quantities[item_id]:,} qty</small>"
            "</div>"
        )
    finding_rows = []
    for finding in finding_list:
        finding_rows.append(
            f'<li class="{html.escape(finding.severity)}">'
            f"<span>{html.escape(finding.severity.upper())}</span>"
            f"<div><strong>{html.escape(finding.code)}</strong> "
            f"<code>{html.escape(finding.path)}</code>"
            f"<p>{html.escape(finding.message)}</p></div>"
            "</li>"
        )
    embedded = html.escape(json_text(report))
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <meta name="color-scheme" content="dark">
  <title>{html.escape(title)}</title>
  <style>
    :root{{--ink:#f5efe5;--muted:#aaa299;--panel:#181a1f;--line:#30333b;
      --ember:#ff7043;--gold:#ffc857;--mint:#62d6a7;--bad:#ff6b7d}}
    *{{box-sizing:border-box}} body{{margin:0;background:#0d0f13;color:var(--ink);
      font:15px/1.55 ui-sans-serif,system-ui,sans-serif}}
    body:before{{content:"";position:fixed;inset:0;pointer-events:none;opacity:.3;
      background:radial-gradient(circle at 15% 0,#5a2c1e 0,transparent 32rem),
      radial-gradient(circle at 90% 20%,#3b3212 0,transparent 26rem)}}
    main{{position:relative;width:min(1120px,calc(100% - 32px));margin:0 auto;padding:58px 0 80px}}
    header{{display:grid;grid-template-columns:1fr auto;gap:24px;align-items:end;
      padding-bottom:26px;border-bottom:1px solid var(--line)}}
    .eyebrow{{color:var(--gold);font:700 12px/1 ui-monospace,monospace;letter-spacing:.18em}}
    h1{{font-size:clamp(36px,7vw,76px);line-height:.95;margin:14px 0 12px;letter-spacing:-.055em}}
    header p{{margin:0;color:var(--muted);max-width:700px}}
    .stamp{{padding:9px 13px;border:1px solid currentColor;border-radius:99px;font-weight:800;
      color:{"var(--mint)" if passed else "var(--bad)"}}}
    .metrics{{display:grid;grid-template-columns:repeat(3,1fr);gap:14px;margin:26px 0}}
    .metric,.section{{background:color-mix(in srgb,var(--panel) 92%,transparent);
      border:1px solid var(--line);border-radius:16px;box-shadow:0 18px 60px #0005}}
    .metric{{padding:18px;display:grid;gap:4px}} .metric span,.metric small{{color:var(--muted)}}
    .metric strong{{font-size:28px;color:var(--gold)}}
    .section{{margin-top:18px;padding:24px;overflow:auto}} h2{{margin:0 0 18px;font-size:20px}}
    table{{width:100%;border-collapse:collapse;min-width:720px}} th{{color:var(--muted);
      text-align:left;font-size:12px;text-transform:uppercase;letter-spacing:.08em}}
    th,td{{padding:12px;border-bottom:1px solid var(--line)}} td small{{display:block;color:var(--muted)}}
    code{{font-family:ui-monospace,SFMono-Regular,Consolas,monospace;color:#f1c9b8}}
    .bar-row{{display:grid;grid-template-columns:minmax(150px,1fr) 3fr 84px 74px;gap:12px;
      align-items:center;margin:11px 0}} .bar-track{{height:9px;background:#292c33;border-radius:99px;overflow:hidden}}
    .bar-track span{{display:block;height:100%;background:linear-gradient(90deg,var(--ember),var(--gold));
      border-radius:inherit}} .bar-row b,.bar-row small{{text-align:right}} .bar-row small{{color:var(--muted)}}
    ul{{list-style:none;padding:0;margin:0}} li{{display:flex;gap:12px;padding:13px 0;border-bottom:1px solid var(--line)}}
    li>span{{font:800 11px/1 ui-monospace,monospace;min-width:62px;padding-top:5px}}
    li.error>span{{color:var(--bad)}} li.warning>span{{color:var(--gold)}} li.note>span{{color:var(--mint)}}
    li p{{margin:4px 0 0;color:var(--muted)}} details{{margin-top:18px}} pre{{white-space:pre-wrap;color:var(--muted)}}
    footer{{margin-top:24px;color:var(--muted);font-size:12px}}
    @media(max-width:720px){{header{{grid-template-columns:1fr}}.metrics{{grid-template-columns:1fr}}
      .bar-row{{grid-template-columns:1fr 70px}}.bar-track{{grid-column:1/-1}}.bar-row small{{display:none}}}}
  </style>
</head>
<body>
<main>
  <header>
    <div><div class="eyebrow">DETERMINISTIC LOOT EVIDENCE</div>
      <h1>{html.escape(title)}</h1>
      <p>{html.escape(report.source)} · SHA-256 {html.escape(report.spec_fingerprint[:16])}…</p>
    </div>
    <div class="stamp">{"PASS" if passed else "FAIL"}</div>
  </header>
  <section class="metrics">{"".join(cards)}</section>
  <section class="section"><h2>Player-experience tails</h2>
    <table><thead><tr><th>Expectation</th><th>Hit rate</th><th>p50</th><th>p95</th><th>p99</th><th>Max dry</th></tr></thead>
    <tbody>{"".join(target_rows) if target_rows else '<tr><td colspan="6">No expectations configured.</td></tr>'}</tbody></table>
  </section>
  <section class="section"><h2>Item hit rates per roll</h2>{"".join(item_rows)}</section>
  <section class="section"><h2>Findings</h2>
    <ul>{"".join(finding_rows) if finding_rows else '<li class="note"><span>PASS</span><div>No findings.</div></li>'}</ul>
  </section>
  <details class="section"><summary>Embedded deterministic JSON</summary><pre>{embedded}</pre></details>
  <footer>Generated locally by LootLint. No telemetry, remote assets, or wall-clock fields.</footer>
</main>
</body>
</html>
"""


def sarif_data(findings: Iterable[Finding], *, source: str) -> dict[str, Any]:
    """Render SARIF 2.1.0 diagnostics for GitHub code scanning."""

    finding_list = list(findings)
    levels = {"error": "error", "warning": "warning", "note": "note"}
    rules = {
        finding.code: {
            "id": finding.code,
            "shortDescription": {"text": finding.message},
            "help": {
                "text": (
                    "See https://github.com/KanadeK/lootlint/blob/main/docs/"
                    "RULES.md for rule details."
                )
            },
        }
        for finding in finding_list
    }
    return {
        "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
        "version": "2.1.0",
        "runs": [
            {
                "tool": {
                    "driver": {
                        "name": "LootLint",
                        "informationUri": "https://github.com/KanadeK/lootlint",
                        "rules": [rules[rule_id] for rule_id in sorted(rules)],
                    }
                },
                "results": [
                    {
                        "ruleId": finding.code,
                        "level": levels[finding.severity],
                        "message": {"text": finding.message},
                        "locations": [
                            {
                                "physicalLocation": {
                                    "artifactLocation": {"uri": source},
                                },
                                "logicalLocations": [{"fullyQualifiedName": finding.path}],
                            }
                        ],
                        "properties": finding.details,
                    }
                    for finding in finding_list
                ],
            }
        ],
    }

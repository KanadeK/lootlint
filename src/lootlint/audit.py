"""Project-owned loot budgets evaluated against deterministic simulation."""

from __future__ import annotations

from lootlint.analysis import simulate
from lootlint.models import AuditReport, Expectation, Finding, LootSpec, TargetMetrics
from lootlint.selectors import entry_yields_any, matching_items
from lootlint.validation import has_errors, validate_spec


def _error(code: str, message: str, path: str, **details: object) -> Finding:
    return Finding(
        code=code,
        severity="error",
        message=message,
        path=path,
        details=details,
    )


def _hard_pity_covers(spec: LootSpec, expectation: Expectation) -> bool:
    selected_items = matching_items(spec, expectation.selector)
    for rule in spec.pity:
        if rule.guarantee_at is None:
            continue
        table = spec.tables.get(rule.table)
        if table is None:
            continue
        target_entry = next(
            (entry for entry in table.entries if entry.id == rule.entry),
            None,
        )
        if target_entry is not None and entry_yields_any(spec, target_entry, selected_items):
            return True
    return False


def _expectation_findings(
    spec: LootSpec,
    expectation: Expectation,
    metrics: TargetMetrics,
    index: int,
) -> list[Finding]:
    path = f"expectations[{index}]"
    findings: list[Finding] = []
    if expectation.min_hit_rate is not None and metrics.hit_rate < expectation.min_hit_rate:
        findings.append(
            _error(
                "LL2001",
                (
                    f"{expectation.id!r} hit rate {metrics.hit_rate:.6f} is below "
                    f"minimum {expectation.min_hit_rate:.6f}"
                ),
                f"{path}.min_hit_rate",
                observed=metrics.hit_rate,
                required=expectation.min_hit_rate,
                ci95_low=metrics.hit_rate_ci95_low,
                ci95_high=metrics.hit_rate_ci95_high,
            )
        )
    if expectation.max_hit_rate is not None and metrics.hit_rate > expectation.max_hit_rate:
        findings.append(
            _error(
                "LL2002",
                (
                    f"{expectation.id!r} hit rate {metrics.hit_rate:.6f} exceeds "
                    f"maximum {expectation.max_hit_rate:.6f}"
                ),
                f"{path}.max_hit_rate",
                observed=metrics.hit_rate,
                required=expectation.max_hit_rate,
                ci95_low=metrics.hit_rate_ci95_low,
                ci95_high=metrics.hit_rate_ci95_high,
            )
        )
    if (
        expectation.max_p99_first_hit is not None
        and metrics.first_hit_p99 > expectation.max_p99_first_hit
    ):
        findings.append(
            _error(
                "LL2003",
                (
                    f"{expectation.id!r} p99 first hit is {metrics.first_hit_p99} rolls, "
                    f"above budget {expectation.max_p99_first_hit}"
                ),
                f"{path}.max_p99_first_hit",
                observed=metrics.first_hit_p99,
                required=expectation.max_p99_first_hit,
                unreached_rate=metrics.unreached_rate,
            )
        )
    if (
        expectation.max_dry_streak is not None
        and metrics.max_dry_streak_observed > expectation.max_dry_streak
    ):
        findings.append(
            _error(
                "LL2004",
                (
                    f"{expectation.id!r} observed dry streak "
                    f"{metrics.max_dry_streak_observed} exceeds budget "
                    f"{expectation.max_dry_streak}"
                ),
                f"{path}.max_dry_streak",
                observed=metrics.max_dry_streak_observed,
                required=expectation.max_dry_streak,
            )
        )
    if expectation.hard_pity_required and not _hard_pity_covers(spec, expectation):
        findings.append(
            _error(
                "LL2005",
                f"{expectation.id!r} requires a reachable hard-pity rule",
                f"{path}.hard_pity_required",
                selector=expectation.selector,
            )
        )
    return findings


def audit_spec(
    spec: LootSpec,
    *,
    players: int | None = None,
    rolls_per_player: int | None = None,
    seed: int | None = None,
) -> AuditReport:
    """Validate, simulate, and enforce only the budgets declared by the project."""

    findings = list(validate_spec(spec))
    if has_errors(findings):
        return AuditReport(simulation=None, findings=tuple(findings))
    report = simulate(
        spec,
        players=players,
        rolls_per_player=rolls_per_player,
        seed=seed,
    )
    metrics_by_id = {metrics.expectation: metrics for metrics in report.targets}
    for index, expectation in enumerate(spec.expectations):
        findings.extend(
            _expectation_findings(
                spec,
                expectation,
                metrics_by_id[expectation.id],
                index,
            )
        )
    return AuditReport(
        simulation=report,
        findings=tuple(
            sorted(
                findings,
                key=lambda finding: (
                    finding.severity,
                    finding.code,
                    finding.path,
                    finding.message,
                ),
            )
        ),
    )

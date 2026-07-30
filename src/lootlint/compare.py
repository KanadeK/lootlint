"""Paired-seed regression comparison for loot specification revisions."""

from __future__ import annotations

from lootlint.analysis import simulate
from lootlint.models import (
    ComparisonReport,
    Finding,
    ItemDrift,
    LootSpec,
    TargetDrift,
)
from lootlint.validation import has_errors, validate_spec


def compare_specs(
    baseline: LootSpec,
    candidate: LootSpec,
    *,
    players: int | None = None,
    rolls_per_player: int | None = None,
    seed: int | None = None,
    max_rate_delta: float | None = None,
    max_p99_delta: int | None = None,
) -> ComparisonReport:
    """Compare two specs under the same independent-player random streams."""

    structural = [
        *(
            Finding(
                code=finding.code,
                severity=finding.severity,
                message=f"baseline: {finding.message}",
                path=f"baseline:{finding.path}",
                details=finding.details,
            )
            for finding in validate_spec(baseline)
        ),
        *(
            Finding(
                code=finding.code,
                severity=finding.severity,
                message=f"candidate: {finding.message}",
                path=f"candidate:{finding.path}",
                details=finding.details,
            )
            for finding in validate_spec(candidate)
        ),
    ]
    if has_errors(structural):
        return ComparisonReport(
            baseline_fingerprint=baseline.fingerprint,
            candidate_fingerprint=candidate.fingerprint,
            players=players or candidate.simulation.players,
            rolls_per_player=rolls_per_player or candidate.simulation.rolls_per_player,
            seed=seed if seed is not None else candidate.simulation.seed,
            item_drift=(),
            target_drift=(),
            findings=tuple(structural),
        )
    player_count = players if players is not None else candidate.simulation.players
    roll_count = (
        rolls_per_player if rolls_per_player is not None else candidate.simulation.rolls_per_player
    )
    base_seed = seed if seed is not None else candidate.simulation.seed
    baseline_report = simulate(
        baseline,
        players=player_count,
        rolls_per_player=roll_count,
        seed=base_seed,
    )
    candidate_report = simulate(
        candidate,
        players=player_count,
        rolls_per_player=roll_count,
        seed=base_seed,
    )
    item_ids = sorted(set(baseline.items) | set(candidate.items))
    item_drift = tuple(
        sorted(
            (
                ItemDrift(
                    item=item_id,
                    baseline_rate=baseline_report.item_hit_rates.get(item_id, 0.0),
                    candidate_rate=candidate_report.item_hit_rates.get(item_id, 0.0),
                    absolute_delta=(
                        candidate_report.item_hit_rates.get(item_id, 0.0)
                        - baseline_report.item_hit_rates.get(item_id, 0.0)
                    ),
                )
                for item_id in item_ids
            ),
            key=lambda drift: (-abs(drift.absolute_delta), drift.item),
        )
    )
    baseline_targets = {metrics.expectation: metrics for metrics in baseline_report.targets}
    candidate_targets = {metrics.expectation: metrics for metrics in candidate_report.targets}
    shared_expectations = sorted(baseline_targets.keys() & candidate_targets.keys())
    target_drift = tuple(
        TargetDrift(
            expectation=expectation_id,
            baseline_p99=baseline_targets[expectation_id].first_hit_p99,
            candidate_p99=candidate_targets[expectation_id].first_hit_p99,
            p99_delta=(
                candidate_targets[expectation_id].first_hit_p99
                - baseline_targets[expectation_id].first_hit_p99
            ),
            baseline_hit_rate=baseline_targets[expectation_id].hit_rate,
            candidate_hit_rate=candidate_targets[expectation_id].hit_rate,
            hit_rate_delta=(
                candidate_targets[expectation_id].hit_rate
                - baseline_targets[expectation_id].hit_rate
            ),
        )
        for expectation_id in shared_expectations
    )
    findings = list(structural)
    if max_rate_delta is not None:
        if max_rate_delta < 0:
            msg = "max_rate_delta cannot be negative"
            raise ValueError(msg)
        for item_change in item_drift:
            if abs(item_change.absolute_delta) > max_rate_delta:
                findings.append(
                    Finding(
                        code="LL3001",
                        severity="error",
                        message=(
                            f"{item_change.item!r} per-roll hit rate changed by "
                            f"{item_change.absolute_delta:+.6f}, "
                            f"beyond ±{max_rate_delta:.6f}"
                        ),
                        path=f"items.{item_change.item}",
                        details={
                            "baseline_rate": item_change.baseline_rate,
                            "candidate_rate": item_change.candidate_rate,
                            "delta": item_change.absolute_delta,
                            "limit": max_rate_delta,
                        },
                    )
                )
    if max_p99_delta is not None:
        if max_p99_delta < 0:
            msg = "max_p99_delta cannot be negative"
            raise ValueError(msg)
        for target_change in target_drift:
            if target_change.p99_delta > max_p99_delta:
                findings.append(
                    Finding(
                        code="LL3002",
                        severity="error",
                        message=(
                            f"{target_change.expectation!r} p99 first hit "
                            f"regressed by {target_change.p99_delta} rolls, "
                            f"beyond +{max_p99_delta}"
                        ),
                        path=f"expectations.{target_change.expectation}",
                        details={
                            "baseline_p99": target_change.baseline_p99,
                            "candidate_p99": target_change.candidate_p99,
                            "delta": target_change.p99_delta,
                            "limit": max_p99_delta,
                        },
                    )
                )
    return ComparisonReport(
        baseline_fingerprint=baseline.fingerprint,
        candidate_fingerprint=candidate.fingerprint,
        players=player_count,
        rolls_per_player=roll_count,
        seed=base_seed,
        item_drift=item_drift,
        target_drift=target_drift,
        findings=tuple(
            sorted(
                findings,
                key=lambda finding: (
                    finding.severity,
                    finding.code,
                    finding.path,
                ),
            )
        ),
    )

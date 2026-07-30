"""Counterexample seed search and exact replay receipts."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from lootlint.engine import LootEngine
from lootlint.models import HuntReceipt, LootSpec, RollOutcome
from lootlint.prng import StableRandom
from lootlint.selectors import matching_items, selector_matches


class ReceiptError(ValueError):
    """Raised when a replay receipt is malformed."""


def _max_streak(outcomes: list[RollOutcome], spec: LootSpec, selector: str) -> int:
    current = 0
    maximum = 0
    for outcome in outcomes:
        hit = any(selector_matches(spec, selector, drop.item) for drop in outcome.drops)
        if hit:
            current = 0
        else:
            current += 1
            maximum = max(maximum, current)
    return maximum


def _run_seed(
    engine: LootEngine,
    seed: int,
    rolls: int,
    *,
    capture: bool,
) -> list[RollOutcome]:
    rng = StableRandom(seed)
    state = engine.new_pity_state()
    return [engine.roll(rng, state, capture=capture) for _ in range(rolls)]


def _outcome_dict(index: int, outcome: RollOutcome) -> dict[str, object]:
    return {
        "roll": index,
        "drops": [{"item": drop.item, "quantity": drop.quantity} for drop in outcome.drops],
        "events": [
            {
                "table": event.table,
                "entry": event.entry,
                "ticket": event.ticket,
                "total_weight": event.total_weight,
                "adjusted_weight": event.adjusted_weight,
                "pity_before": dict(sorted(event.pity_before.items())),
                "pity_after": dict(sorted(event.pity_after.items())),
            }
            for event in outcome.events
        ],
    }


def hunt_counterexample(
    spec: LootSpec,
    *,
    target: str,
    minimum_misses: int,
    seeds: int,
    rolls: int,
    start_seed: int = 0,
) -> tuple[HuntReceipt, bool]:
    """Find the first seed meeting a dry-streak threshold, or return the worst seed."""

    if not matching_items(spec, target):
        msg = f"selector {target!r} matches no items"
        raise ValueError(msg)
    if minimum_misses < 0 or seeds <= 0 or rolls <= 0 or start_seed < 0:
        msg = "minimum_misses/start_seed cannot be negative; seeds/rolls must be positive"
        raise ValueError(msg)
    engine = LootEngine(spec)
    best_seed = start_seed
    best_streak = -1
    met_threshold = False
    for candidate_seed in range(start_seed, start_seed + seeds):
        outcomes = _run_seed(engine, candidate_seed, rolls, capture=False)
        streak = _max_streak(outcomes, spec, target)
        if streak > best_streak:
            best_seed = candidate_seed
            best_streak = streak
        if streak >= minimum_misses:
            best_seed = candidate_seed
            best_streak = streak
            met_threshold = True
            break
    captured = _run_seed(engine, best_seed, rolls, capture=True)
    receipt = HuntReceipt(
        schema_version=1,
        spec_fingerprint=spec.fingerprint,
        target=target,
        seed=best_seed,
        rolls=rolls,
        max_dry_streak=best_streak,
        outcomes=tuple(
            _outcome_dict(index, outcome) for index, outcome in enumerate(captured, start=1)
        ),
    )
    return receipt, met_threshold


def receipt_to_dict(receipt: HuntReceipt) -> dict[str, object]:
    """Convert a receipt to stable JSON-compatible data."""

    return {
        "schema_version": receipt.schema_version,
        "spec_fingerprint": receipt.spec_fingerprint,
        "target": receipt.target,
        "seed": receipt.seed,
        "rolls": receipt.rolls,
        "max_dry_streak": receipt.max_dry_streak,
        "outcomes": list(receipt.outcomes),
    }


def load_receipt(path: str | Path) -> HuntReceipt:
    """Load and minimally type-check a replay receipt."""

    source = Path(path)
    try:
        raw_value: object = json.loads(source.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ReceiptError(f"cannot decode receipt: {exc}") from exc
    if not isinstance(raw_value, dict):
        raise ReceiptError("receipt root must be an object")
    raw: dict[str, Any] = raw_value
    try:
        outcomes_value = raw["outcomes"]
        if not isinstance(outcomes_value, list) or not all(
            isinstance(outcome, dict) for outcome in outcomes_value
        ):
            raise ReceiptError("outcomes must be an array of objects")
        return HuntReceipt(
            schema_version=int(raw["schema_version"]),
            spec_fingerprint=str(raw["spec_fingerprint"]),
            target=str(raw["target"]),
            seed=int(raw["seed"]),
            rolls=int(raw["rolls"]),
            max_dry_streak=int(raw["max_dry_streak"]),
            outcomes=tuple(outcomes_value),
        )
    except (KeyError, TypeError, ValueError) as exc:
        raise ReceiptError(f"missing or invalid receipt field: {exc}") from exc


def replay_receipt(spec: LootSpec, receipt: HuntReceipt) -> tuple[bool, str]:
    """Replay exact outcomes and detect spec or runtime drift."""

    if receipt.schema_version != 1:
        return False, f"unsupported receipt schema {receipt.schema_version}"
    if receipt.spec_fingerprint != spec.fingerprint:
        return (
            False,
            (
                "spec fingerprint mismatch: "
                f"receipt={receipt.spec_fingerprint} current={spec.fingerprint}"
            ),
        )
    engine = LootEngine(spec)
    outcomes = _run_seed(engine, receipt.seed, receipt.rolls, capture=True)
    actual = tuple(_outcome_dict(index, outcome) for index, outcome in enumerate(outcomes, start=1))
    if actual != receipt.outcomes:
        mismatch_index = next(
            (
                index
                for index, (expected, observed) in enumerate(
                    zip(receipt.outcomes, actual, strict=False),
                    start=1,
                )
                if expected != observed
            ),
            min(len(actual), len(receipt.outcomes)) + 1,
        )
        return False, f"replay diverged at roll {mismatch_index}"
    observed_streak = _max_streak(outcomes, spec, receipt.target)
    if observed_streak != receipt.max_dry_streak:
        return (
            False,
            (
                "replay dry-streak mismatch: "
                f"receipt={receipt.max_dry_streak} observed={observed_streak}"
            ),
        )
    return (
        True,
        (
            f"replay matched {receipt.rolls} rolls for seed {receipt.seed}; "
            f"max dry streak {observed_streak}"
        ),
    )

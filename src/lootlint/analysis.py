"""Deterministic Monte Carlo analysis focused on player-experienced tail risk."""

from __future__ import annotations

import math
from collections import Counter

from lootlint.engine import LootEngine
from lootlint.models import LootSpec, SimulationReport, TargetMetrics
from lootlint.prng import StableRandom, derive_seed
from lootlint.selectors import expectation_matches


def nearest_rank(values: list[int], percentile: float) -> int:
    """Return a deterministic nearest-rank percentile."""

    if not values:
        msg = "cannot calculate a percentile of an empty sequence"
        raise ValueError(msg)
    if not 0 <= percentile <= 1:
        msg = "percentile must be between 0 and 1"
        raise ValueError(msg)
    ordered = sorted(values)
    rank = max(1, math.ceil(percentile * len(ordered)))
    return ordered[rank - 1]


def wilson_interval(
    successes: int, trials: int, *, z: float = 1.959963984540054
) -> tuple[float, float]:
    """Return the two-sided Wilson score interval for a binomial proportion."""

    if trials <= 0:
        return 0.0, 0.0
    probability = successes / trials
    z_squared = z * z
    denominator = 1 + z_squared / trials
    center = (probability + z_squared / (2 * trials)) / denominator
    margin = (
        z
        * math.sqrt(probability * (1 - probability) / trials + z_squared / (4 * trials * trials))
        / denominator
    )
    return max(0.0, center - margin), min(1.0, center + margin)


def simulate(
    spec: LootSpec,
    *,
    players: int | None = None,
    rolls_per_player: int | None = None,
    seed: int | None = None,
) -> SimulationReport:
    """Run independent players through a deterministic, reproducible workload."""

    player_count = players if players is not None else spec.simulation.players
    roll_count = (
        rolls_per_player if rolls_per_player is not None else spec.simulation.rolls_per_player
    )
    base_seed = seed if seed is not None else spec.simulation.seed
    if player_count <= 0 or roll_count <= 0:
        msg = "players and rolls_per_player must be positive"
        raise ValueError(msg)
    engine = LootEngine(spec)
    item_roll_hits: Counter[str] = Counter()
    item_quantities: Counter[str] = Counter()
    expectation_hit_rolls: Counter[str] = Counter()
    expectation_first_hits: dict[str, list[int]] = {
        expectation.id: [] for expectation in spec.expectations
    }
    expectation_max_streaks: dict[str, list[int]] = {
        expectation.id: [] for expectation in spec.expectations
    }

    for player_index in range(player_count):
        rng = StableRandom(derive_seed(base_seed, player_index))
        pity_state = engine.new_pity_state()
        first_hits: dict[str, int | None] = {
            expectation.id: None for expectation in spec.expectations
        }
        current_streaks = {expectation.id: 0 for expectation in spec.expectations}
        max_streaks = {expectation.id: 0 for expectation in spec.expectations}
        for roll_index in range(1, roll_count + 1):
            outcome = engine.roll(rng, pity_state)
            rolled_items = {drop.item for drop in outcome.drops}
            for item_id in rolled_items:
                item_roll_hits[item_id] += 1
            for drop in outcome.drops:
                item_quantities[drop.item] += drop.quantity
            for expectation in spec.expectations:
                hit = any(
                    expectation_matches(spec, expectation, item_id) for item_id in rolled_items
                )
                if hit:
                    expectation_hit_rolls[expectation.id] += 1
                    if first_hits[expectation.id] is None:
                        first_hits[expectation.id] = roll_index
                    current_streaks[expectation.id] = 0
                else:
                    current_streaks[expectation.id] += 1
                    max_streaks[expectation.id] = max(
                        max_streaks[expectation.id],
                        current_streaks[expectation.id],
                    )
        for expectation in spec.expectations:
            first = first_hits[expectation.id]
            expectation_first_hits[expectation.id].append(
                first if first is not None else roll_count + 1
            )
            expectation_max_streaks[expectation.id].append(max_streaks[expectation.id])

    total_rolls = player_count * roll_count
    item_ids = sorted(spec.items)
    targets: list[TargetMetrics] = []
    for expectation in spec.expectations:
        hit_rolls = expectation_hit_rolls[expectation.id]
        target_first_hits = expectation_first_hits[expectation.id]
        streaks = expectation_max_streaks[expectation.id]
        unreached_players = sum(value == roll_count + 1 for value in target_first_hits)
        ci_low, ci_high = wilson_interval(hit_rolls, total_rolls)
        targets.append(
            TargetMetrics(
                expectation=expectation.id,
                selector=expectation.selector,
                hit_rolls=hit_rolls,
                hit_rate=hit_rolls / total_rolls,
                hit_rate_ci95_low=ci_low,
                hit_rate_ci95_high=ci_high,
                first_hit_p50=nearest_rank(target_first_hits, 0.50),
                first_hit_p90=nearest_rank(target_first_hits, 0.90),
                first_hit_p95=nearest_rank(target_first_hits, 0.95),
                first_hit_p99=nearest_rank(target_first_hits, 0.99),
                unreached_players=unreached_players,
                unreached_rate=unreached_players / player_count,
                max_dry_streak_observed=max(streaks, default=0),
                player_max_dry_streak_p95=nearest_rank(streaks, 0.95),
                player_max_dry_streak_p99=nearest_rank(streaks, 0.99),
            )
        )
    return SimulationReport(
        spec_fingerprint=spec.fingerprint,
        source=spec.source.name,
        players=player_count,
        rolls_per_player=roll_count,
        seed=base_seed,
        total_rolls=total_rolls,
        item_roll_hits={item_id: item_roll_hits[item_id] for item_id in item_ids},
        item_quantities={item_id: item_quantities[item_id] for item_id in item_ids},
        item_hit_rates={item_id: item_roll_hits[item_id] / total_rolls for item_id in item_ids},
        targets=tuple(targets),
    )

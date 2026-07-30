"""Simulation metrics and acceptance gates."""

from __future__ import annotations

import pytest

from lootlint.analysis import nearest_rank, simulate, wilson_interval
from lootlint.audit import audit_spec
from lootlint.parser import load_spec

from .conftest import EXAMPLES


def test_nearest_rank_and_wilson_boundaries() -> None:
    assert nearest_rank([5, 1, 3, 2, 4], 0.5) == 3
    assert wilson_interval(0, 0) == (0.0, 0.0)
    low, high = wilson_interval(50, 100)
    assert low == pytest.approx(0.4038, abs=0.001)
    assert high == pytest.approx(0.5962, abs=0.001)

    with pytest.raises(ValueError, match="empty"):
        nearest_rank([], 0.5)
    with pytest.raises(ValueError, match="between"):
        nearest_rank([1], 2)


def test_simulation_is_reproducible_and_pity_bounds_tail(simple_spec) -> None:
    first = simulate(simple_spec, players=80, rolls_per_player=8, seed=55)
    second = simulate(simple_spec, players=80, rolls_per_player=8, seed=55)
    target = first.targets[0]

    assert first == second
    assert target.first_hit_p99 <= 3
    assert target.max_dry_streak_observed <= 2
    assert target.unreached_players == 0
    assert first.item_quantities["crown"] > 0


def test_simulation_rejects_empty_workload(simple_spec) -> None:
    with pytest.raises(ValueError, match="positive"):
        simulate(simple_spec, players=0)


def test_healthy_example_audit_passes() -> None:
    spec = load_spec(EXAMPLES / "roguelike" / "loot.toml")

    report = audit_spec(spec, players=300, rolls_per_player=60)

    assert report.passed
    assert report.simulation is not None
    assert report.findings == ()


def test_broken_example_exposes_rate_tail_and_missing_pity() -> None:
    spec = load_spec(EXAMPLES / "broken-pity" / "loot.toml")

    report = audit_spec(spec, players=300, rolls_per_player=80)
    codes = {finding.code for finding in report.findings}

    assert not report.passed
    assert {"LL2001", "LL2003", "LL2004", "LL2005"} <= codes


def test_structural_error_skips_simulation(spec_factory) -> None:
    value = {
        "version": 1,
        "root": "missing",
        "items": {},
        "tables": {},
    }

    report = audit_spec(spec_factory(value))

    assert report.simulation is None
    assert not report.passed

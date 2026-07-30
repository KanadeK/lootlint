"""Reference runtime and deterministic PRNG behavior."""

from __future__ import annotations

import pytest

from lootlint.engine import InvalidLootSpecError, LootEngine
from lootlint.prng import StableRandom, derive_seed

from .conftest import raw_spec


def test_prng_golden_vectors() -> None:
    rng = StableRandom(42)

    assert [rng.next_u64() for _ in range(5)] == [
        13679457532755275413,
        2949826092126892291,
        5139283748462763858,
        6349198060258255764,
        701532786141963250,
    ]
    assert [derive_seed(42, index) for index in range(3)] == [
        5006236285904387910,
        12234890524640051791,
        10433078466291914965,
    ]


def test_randbelow_and_randint_reject_invalid_ranges() -> None:
    rng = StableRandom(1)

    with pytest.raises(ValueError, match="positive"):
        rng.randbelow(0)
    with pytest.raises(ValueError, match="upper"):
        rng.randint(2, 1)
    assert 2 <= rng.randint(2, 4) <= 4


def test_hard_pity_guarantees_third_roll_and_resets(simple_spec) -> None:
    engine = LootEngine(simple_spec)
    state = engine.new_pity_state()
    rng = StableRandom(3)

    outcomes = [engine.roll(rng, state, capture=True) for _ in range(3)]

    assert [outcome.drops[0].item for outcome in outcomes] == [
        "coin",
        "coin",
        "crown",
    ]
    assert outcomes[2].events[0].total_weight == 5
    assert outcomes[2].events[0].pity_before == {"crown_pity": 2}
    assert outcomes[2].events[0].pity_after == {"crown_pity": 0}
    assert state == {"crown_pity": 0}


def test_same_seed_produces_same_trace(simple_spec) -> None:
    engine = LootEngine(simple_spec)

    first = engine.roll(StableRandom(99), capture=True)
    second = engine.roll(StableRandom(99), capture=True)

    assert first == second


def test_nested_table_quantity_and_without_replacement(spec_factory) -> None:
    value = raw_spec()
    value["pity"] = {}
    value["expectations"] = []
    value["items"]["gem"] = {"tags": ["rare"]}
    value["tables"] = {
        "chest": {
            "draws": 2,
            "replacement": False,
            "entries": [
                {"id": "coins", "item": "coin", "weight": 1, "quantity": [2, 2]},
                {"id": "nested", "table": "nested", "weight": 1},
            ],
        },
        "nested": {"entries": [{"id": "gem", "item": "gem", "weight": 1}]},
    }
    engine = LootEngine(spec_factory(value))

    outcome = engine.roll(StableRandom(7), capture=True)

    assert {drop.item for drop in outcome.drops} == {"coin", "gem"}
    assert next(drop.quantity for drop in outcome.drops if drop.item == "coin") == 2
    assert len(outcome.events) == 3


def test_explicit_nothing_emits_no_drop(spec_factory) -> None:
    value = raw_spec()
    value["pity"] = {}
    value["expectations"] = []
    value["tables"]["chest"]["entries"] = [{"id": "empty", "nothing": True, "weight": 1}]
    outcome = LootEngine(spec_factory(value)).roll(StableRandom(0), capture=True)

    assert outcome.drops == ()
    assert outcome.events[0].entry == "empty"


def test_reset_on_hit_false_preserves_counter(spec_factory) -> None:
    value = raw_spec()
    value["tables"]["chest"]["entries"] = [{"id": "crown", "item": "crown", "weight": 1}]
    value["pity"]["crown_pity"]["reset_on_hit"] = False
    spec = spec_factory(value)
    engine = LootEngine(spec)
    state = {"crown_pity": 7}

    engine.roll(StableRandom(0), state)

    assert state["crown_pity"] == 7


def test_invalid_spec_cannot_run(spec_factory) -> None:
    value = raw_spec()
    value["root"] = "missing"

    with pytest.raises(InvalidLootSpecError, match="LL1002"):
        LootEngine(spec_factory(value))

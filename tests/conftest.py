"""Shared deterministic fixtures."""

from __future__ import annotations

from copy import deepcopy
from pathlib import Path
from typing import Any

import pytest

from lootlint.models import LootSpec
from lootlint.parser import parse_spec

ROOT = Path(__file__).parents[1]
EXAMPLES = ROOT / "examples"


def raw_spec() -> dict[str, Any]:
    """Return a compact valid spec with nested rewards and a three-roll ceiling."""

    return {
        "version": 1,
        "root": "chest",
        "simulation": {"players": 100, "rolls_per_player": 8, "seed": 42},
        "items": {
            "coin": {"label": "Coin", "tags": ["common"]},
            "crown": {"label": "Crown", "tags": ["legendary"]},
        },
        "tables": {
            "chest": {
                "draws": 1,
                "replacement": True,
                "entries": [
                    {"id": "coin", "item": "coin", "weight": 1_000_000},
                    {"id": "crown", "item": "crown", "weight": 1},
                ],
            }
        },
        "pity": {
            "crown_pity": {
                "table": "chest",
                "entry": "crown",
                "starts_after": 1,
                "add_weight_per_miss": 2,
                "guarantee_at": 3,
                "reset_on_hit": True,
            }
        },
        "expectations": [
            {
                "id": "crown-access",
                "tag": "legendary",
                "max_p99_first_hit": 3,
                "max_dry_streak": 2,
                "hard_pity_required": True,
            }
        ],
    }


@pytest.fixture
def spec_factory(tmp_path: Path):
    """Build typed specs from mutable raw dictionaries."""

    def factory(value: dict[str, Any] | None = None, name: str = "loot.json") -> LootSpec:
        source = tmp_path / name
        return parse_spec(deepcopy(value if value is not None else raw_spec()), source=source)

    return factory


@pytest.fixture
def simple_spec(spec_factory) -> LootSpec:
    return spec_factory()

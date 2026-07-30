"""Specification parsing and safety boundaries."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from lootlint.parser import MAX_SPEC_BYTES, SpecParseError, load_spec, parse_spec

from .conftest import EXAMPLES, raw_spec


def test_loads_toml_and_json_examples() -> None:
    toml_spec = load_spec(EXAMPLES / "roguelike" / "loot.toml")
    json_spec = load_spec(EXAMPLES / "raid-chest" / "loot.json")

    assert toml_spec.root == "boss_chest"
    assert toml_spec.tables["common_pool"].draws == 2
    assert json_spec.root == "raid_chest"
    assert json_spec.tables["raid_chest"].replacement is False
    assert len(toml_spec.fingerprint) == 64


def test_fingerprint_ignores_object_key_order(tmp_path: Path) -> None:
    value = raw_spec()
    reordered = dict(reversed(list(value.items())))

    first = parse_spec(value, source=tmp_path / "a.json")
    second = parse_spec(reordered, source=tmp_path / "b.json")

    assert first.fingerprint == second.fingerprint


def test_supports_integer_quantity_and_pity_array(tmp_path: Path) -> None:
    value = raw_spec()
    value["tables"]["chest"]["entries"][0]["quantity"] = 4
    rule = {"id": "array_rule", **value["pity"]["crown_pity"]}
    value["pity"] = [rule]

    spec = parse_spec(value, source=tmp_path / "loot.json")

    assert spec.tables["chest"].entries[0].quantity_min == 4
    assert spec.pity[0].id == "array_rule"


@pytest.mark.parametrize(
    ("mutation", "path"),
    [
        (lambda value: value.update(version="1"), "version"),
        (lambda value: value.update(root=""), "root"),
        (
            lambda value: value["tables"]["chest"]["entries"][0].update(table="other"),
            "tables.chest.entries[0]",
        ),
        (
            lambda value: value["tables"]["chest"]["entries"][0].update(quantity=[1]),
            "quantity",
        ),
        (
            lambda value: value["tables"]["chest"]["entries"][0].update(nothing=False),
            "tables.chest.entries[0]",
        ),
    ],
)
def test_parse_errors_include_logical_path(tmp_path: Path, mutation, path: str) -> None:
    value = raw_spec()
    mutation(value)

    with pytest.raises(SpecParseError) as caught:
        parse_spec(value, source=tmp_path / "loot.json")

    assert path in caught.value.path


def test_load_rejects_unknown_extension_and_malformed_json(tmp_path: Path) -> None:
    unknown = tmp_path / "loot.yaml"
    unknown.write_text("version: 1", encoding="utf-8")
    malformed = tmp_path / "loot.json"
    malformed.write_text("{", encoding="utf-8")

    with pytest.raises(SpecParseError, match=r"\.toml or \.json"):
        load_spec(unknown)
    with pytest.raises(SpecParseError, match="cannot decode"):
        load_spec(malformed)


def test_load_rejects_missing_and_oversized_files(tmp_path: Path) -> None:
    with pytest.raises(SpecParseError, match="cannot read"):
        load_spec(tmp_path / "missing.toml")

    oversized = tmp_path / "large.json"
    oversized.write_bytes(b" " * (MAX_SPEC_BYTES + 1))
    with pytest.raises(SpecParseError, match="safety limit"):
        load_spec(oversized)


def test_json_source_round_trip(tmp_path: Path) -> None:
    source = tmp_path / "loot.json"
    source.write_text(json.dumps(raw_spec()), encoding="utf-8")

    spec = load_spec(source)

    assert spec.source == source.resolve()
    assert spec.items["crown"].tags == ("legendary",)

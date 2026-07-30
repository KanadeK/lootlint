"""JSON/TOML parsing for the LootLint v1 specification."""

from __future__ import annotations

import hashlib
import json
import tomllib
from pathlib import Path
from typing import Any, cast

from lootlint.models import (
    Entry,
    EntryKind,
    Expectation,
    Item,
    LootSpec,
    LootTable,
    PityRule,
    SimulationSettings,
)

MAX_SPEC_BYTES = 5 * 1024 * 1024
QUANTITY_BOUNDS = 2


class SpecParseError(ValueError):
    """Raised when a source document cannot be represented as a LootSpec."""

    def __init__(self, path: str, message: str) -> None:
        self.path = path
        self.message = message
        super().__init__(f"{path}: {message}")


def _mapping(value: object, path: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise SpecParseError(path, "expected an object/table")
    return {str(key): item for key, item in value.items()}


def _list(value: object, path: str) -> list[Any]:
    if not isinstance(value, list):
        raise SpecParseError(path, "expected an array")
    return value


def _string(value: object, path: str, *, default: str | None = None) -> str:
    if value is None and default is not None:
        return default
    if not isinstance(value, str) or not value.strip():
        raise SpecParseError(path, "expected a non-empty string")
    return value.strip()


def _integer(value: object, path: str, *, default: int | None = None) -> int:
    if value is None and default is not None:
        return default
    if isinstance(value, bool) or not isinstance(value, int):
        raise SpecParseError(path, "expected an integer")
    return value


def _number(value: object, path: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise SpecParseError(path, "expected a number")
    return float(value)


def _boolean(value: object, path: str, *, default: bool | None = None) -> bool:
    if value is None and default is not None:
        return default
    if not isinstance(value, bool):
        raise SpecParseError(path, "expected true or false")
    return value


def _optional_integer(value: object, path: str) -> int | None:
    if value is None:
        return None
    return _integer(value, path)


def _optional_number(value: object, path: str) -> float | None:
    if value is None:
        return None
    return _number(value, path)


def _optional_string(value: object, path: str) -> str | None:
    if value is None:
        return None
    return _string(value, path)


def _string_tuple(value: object, path: str) -> tuple[str, ...]:
    if value is None:
        return ()
    values = _list(value, path)
    return tuple(_string(item, f"{path}[{index}]") for index, item in enumerate(values))


def _quantity(value: object, path: str) -> tuple[int, int]:
    if value is None:
        return 1, 1
    if isinstance(value, int) and not isinstance(value, bool):
        return value, value
    values = _list(value, path)
    if len(values) != QUANTITY_BOUNDS:
        raise SpecParseError(path, "expected an integer or [minimum, maximum]")
    return _integer(values[0], f"{path}[0]"), _integer(values[1], f"{path}[1]")


def _parse_item(item_id: str, value: object) -> Item:
    path = f"items.{item_id}"
    raw = _mapping(value, path)
    label = _string(raw.get("label"), f"{path}.label", default=item_id)
    tags = _string_tuple(raw.get("tags"), f"{path}.tags")
    item_value = _optional_number(raw.get("value"), f"{path}.value")
    return Item(id=item_id, label=label, tags=tags, value=item_value)


def _parse_entry(table_id: str, index: int, value: object) -> Entry:
    path = f"tables.{table_id}.entries[{index}]"
    raw = _mapping(value, path)
    kind_keys = [
        key for key in ("item", "table", "nothing") if key in raw and raw.get(key) is not None
    ]
    if len(kind_keys) != 1:
        raise SpecParseError(path, "set exactly one of item, table, or nothing")
    key = kind_keys[0]
    if key == "nothing":
        if raw["nothing"] is not True:
            raise SpecParseError(f"{path}.nothing", "expected true")
        ref = None
        default_id = f"nothing_{index + 1}"
    else:
        ref = _string(raw[key], f"{path}.{key}")
        default_id = ref
    entry_id = _string(raw.get("id"), f"{path}.id", default=default_id)
    weight = _integer(raw.get("weight"), f"{path}.weight")
    quantity_min, quantity_max = _quantity(raw.get("quantity"), f"{path}.quantity")
    return Entry(
        id=entry_id,
        kind=cast(EntryKind, key),
        ref=ref,
        weight=weight,
        quantity_min=quantity_min,
        quantity_max=quantity_max,
    )


def _parse_table(table_id: str, value: object) -> LootTable:
    path = f"tables.{table_id}"
    raw = _mapping(value, path)
    entries_raw = _list(raw.get("entries", []), f"{path}.entries")
    entries = tuple(_parse_entry(table_id, index, entry) for index, entry in enumerate(entries_raw))
    return LootTable(
        id=table_id,
        entries=entries,
        draws=_integer(raw.get("draws"), f"{path}.draws", default=1),
        replacement=_boolean(raw.get("replacement"), f"{path}.replacement", default=True),
    )


def _parse_pity_rule(rule_id: str, value: object, path: str) -> PityRule:
    raw = _mapping(value, path)
    return PityRule(
        id=rule_id,
        table=_string(raw.get("table"), f"{path}.table"),
        entry=_string(raw.get("entry"), f"{path}.entry"),
        starts_after=_integer(raw.get("starts_after"), f"{path}.starts_after", default=0),
        add_weight_per_miss=_integer(
            raw.get("add_weight_per_miss"),
            f"{path}.add_weight_per_miss",
            default=0,
        ),
        guarantee_at=_optional_integer(raw.get("guarantee_at"), f"{path}.guarantee_at"),
        reset_on_hit=_boolean(
            raw.get("reset_on_hit"),
            f"{path}.reset_on_hit",
            default=True,
        ),
    )


def _parse_pity(value: object) -> tuple[PityRule, ...]:
    if value is None:
        return ()
    if isinstance(value, dict):
        raw = _mapping(value, "pity")
        return tuple(
            _parse_pity_rule(rule_id, rule, f"pity.{rule_id}") for rule_id, rule in raw.items()
        )
    values = _list(value, "pity")
    rules: list[PityRule] = []
    for index, rule in enumerate(values):
        path = f"pity[{index}]"
        raw = _mapping(rule, path)
        rule_id = _string(raw.get("id"), f"{path}.id")
        rules.append(_parse_pity_rule(rule_id, raw, path))
    return tuple(rules)


def _parse_expectation(index: int, value: object) -> Expectation:
    path = f"expectations[{index}]"
    raw = _mapping(value, path)
    return Expectation(
        id=_string(raw.get("id"), f"{path}.id"),
        item=_optional_string(raw.get("item"), f"{path}.item"),
        tag=_optional_string(raw.get("tag"), f"{path}.tag"),
        min_hit_rate=_optional_number(raw.get("min_hit_rate"), f"{path}.min_hit_rate"),
        max_hit_rate=_optional_number(raw.get("max_hit_rate"), f"{path}.max_hit_rate"),
        max_p99_first_hit=_optional_integer(
            raw.get("max_p99_first_hit"),
            f"{path}.max_p99_first_hit",
        ),
        max_dry_streak=_optional_integer(
            raw.get("max_dry_streak"),
            f"{path}.max_dry_streak",
        ),
        hard_pity_required=_boolean(
            raw.get("hard_pity_required"),
            f"{path}.hard_pity_required",
            default=False,
        ),
    )


def _parse_settings(value: object) -> SimulationSettings:
    raw = _mapping(value if value is not None else {}, "simulation")
    return SimulationSettings(
        players=_integer(raw.get("players"), "simulation.players", default=2_000),
        rolls_per_player=_integer(
            raw.get("rolls_per_player"),
            "simulation.rolls_per_player",
            default=100,
        ),
        seed=_integer(raw.get("seed"), "simulation.seed", default=20_260_730),
    )


def parse_spec(raw_value: object, *, source: Path) -> LootSpec:
    """Parse a decoded JSON/TOML object into a typed specification."""

    raw = _mapping(raw_value, "$")
    canonical = json.dumps(
        raw,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    fingerprint = hashlib.sha256(canonical).hexdigest()
    items_raw = _mapping(raw.get("items", {}), "items")
    tables_raw = _mapping(raw.get("tables", {}), "tables")
    expectations_raw = _list(raw.get("expectations", []), "expectations")
    return LootSpec(
        version=_integer(raw.get("version"), "version"),
        root=_string(raw.get("root"), "root"),
        items={item_id: _parse_item(item_id, item) for item_id, item in items_raw.items()},
        tables={table_id: _parse_table(table_id, table) for table_id, table in tables_raw.items()},
        pity=_parse_pity(raw.get("pity")),
        expectations=tuple(
            _parse_expectation(index, expectation)
            for index, expectation in enumerate(expectations_raw)
        ),
        simulation=_parse_settings(raw.get("simulation")),
        fingerprint=fingerprint,
        source=source.resolve(),
    )


def load_spec(path: str | Path) -> LootSpec:
    """Load a UTF-8 TOML or JSON specification from disk."""

    source = Path(path).resolve()
    try:
        size = source.stat().st_size
    except OSError as exc:
        raise SpecParseError(str(source), f"cannot read specification: {exc}") from exc
    if size > MAX_SPEC_BYTES:
        raise SpecParseError(str(source), f"file exceeds {MAX_SPEC_BYTES} byte safety limit")
    try:
        if source.suffix.lower() == ".toml":
            with source.open("rb") as handle:
                raw: object = tomllib.load(handle)
        elif source.suffix.lower() == ".json":
            raw = json.loads(source.read_text(encoding="utf-8"))
        else:
            raise SpecParseError(str(source), "expected a .toml or .json file")
    except (OSError, tomllib.TOMLDecodeError, json.JSONDecodeError) as exc:
        raise SpecParseError(str(source), f"cannot decode specification: {exc}") from exc
    return parse_spec(raw, source=source)

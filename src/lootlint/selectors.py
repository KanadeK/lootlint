"""Selector and reachability helpers shared by audits and simulations."""

from __future__ import annotations

from lootlint.models import Entry, Expectation, LootSpec


def expectation_matches(spec: LootSpec, expectation: Expectation, item_id: str) -> bool:
    """Return whether an emitted item matches an expectation selector."""

    if expectation.item is not None:
        return item_id == expectation.item
    item = spec.items.get(item_id)
    return item is not None and expectation.tag in item.tags


def selector_matches(spec: LootSpec, selector: str, item_id: str) -> bool:
    """Match a portable ``item:id`` or ``tag:name`` selector."""

    kind, separator, value = selector.partition(":")
    if not separator or not value:
        return False
    if kind == "item":
        return item_id == value
    item = spec.items.get(item_id)
    return kind == "tag" and item is not None and value in item.tags


def matching_items(spec: LootSpec, selector: str) -> set[str]:
    """Expand a portable selector into concrete item IDs."""

    return {item_id for item_id in spec.items if selector_matches(spec, selector, item_id)}


def entry_yields_any(
    spec: LootSpec,
    entry: Entry,
    item_ids: set[str],
    *,
    seen_tables: frozenset[str] = frozenset(),
) -> bool:
    """Return whether an entry can recursively emit any selected item."""

    if entry.kind == "item":
        return entry.ref in item_ids
    if entry.kind != "table" or entry.ref is None or entry.ref in seen_tables:
        return False
    table = spec.tables.get(entry.ref)
    if table is None:
        return False
    nested_seen = seen_tables | {entry.ref}
    return any(
        entry_yields_any(spec, child, item_ids, seen_tables=nested_seen) for child in table.entries
    )

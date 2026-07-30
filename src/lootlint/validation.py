"""Structural validation rules for LootLint specifications."""

from __future__ import annotations

from collections import Counter
from typing import cast

from lootlint.models import Finding, LootSpec, Severity
from lootlint.selectors import matching_items


def _finding(
    code: str,
    severity: str,
    message: str,
    path: str,
    **details: object,
) -> Finding:
    if severity not in {"error", "warning", "note"}:
        msg = f"unsupported severity: {severity}"
        raise ValueError(msg)
    return Finding(
        code=code,
        severity=cast(Severity, severity),
        message=message,
        path=path,
        details=details,
    )


def _cycle_findings(spec: LootSpec) -> list[Finding]:
    findings: list[Finding] = []
    visited: set[str] = set()
    active: list[str] = []

    def visit(table_id: str) -> None:
        if table_id in active:
            start = active.index(table_id)
            cycle = [*active[start:], table_id]
            findings.append(
                _finding(
                    "LL1010",
                    "error",
                    f"nested table cycle detected: {' -> '.join(cycle)}",
                    f"tables.{table_id}",
                    cycle=cycle,
                )
            )
            return
        if table_id in visited:
            return
        visited.add(table_id)
        active.append(table_id)
        table = spec.tables.get(table_id)
        if table is not None:
            for entry in table.entries:
                if entry.kind == "table" and entry.ref in spec.tables:
                    visit(entry.ref)
        active.pop()

    for table_id in spec.tables:
        visit(table_id)
    return findings


def _reachable(spec: LootSpec) -> tuple[set[str], set[str]]:
    tables: set[str] = set()
    items: set[str] = set()

    def visit(table_id: str) -> None:
        if table_id in tables:
            return
        table = spec.tables.get(table_id)
        if table is None:
            return
        tables.add(table_id)
        for entry in table.entries:
            if entry.kind == "item" and entry.ref is not None:
                items.add(entry.ref)
            elif entry.kind == "table" and entry.ref is not None:
                visit(entry.ref)

    visit(spec.root)
    return tables, items


def validate_spec(spec: LootSpec) -> tuple[Finding, ...]:
    """Return deterministic structural diagnostics without running simulation."""

    findings: list[Finding] = []
    if spec.version != 1:
        findings.append(
            _finding(
                "LL1001",
                "error",
                f"unsupported specification version {spec.version}; expected 1",
                "version",
            )
        )
    if spec.root not in spec.tables:
        findings.append(
            _finding(
                "LL1002",
                "error",
                f"root table {spec.root!r} does not exist",
                "root",
            )
        )
    if not spec.items:
        findings.append(_finding("LL1003", "warning", "specification has no items", "items"))
    if not spec.tables:
        findings.append(_finding("LL1004", "error", "specification has no tables", "tables"))

    for table_id, table in spec.tables.items():
        path = f"tables.{table_id}"
        if table.draws <= 0:
            findings.append(_finding("LL1005", "error", "draws must be positive", f"{path}.draws"))
        if not table.entries:
            findings.append(_finding("LL1006", "error", "table has no entries", path))
        ids = Counter(entry.id for entry in table.entries)
        for entry_id, count in ids.items():
            if count > 1:
                findings.append(
                    _finding(
                        "LL1007",
                        "error",
                        f"entry ID {entry_id!r} appears {count} times",
                        f"{path}.entries",
                    )
                )
        positive_entries = 0
        for index, entry in enumerate(table.entries):
            entry_path = f"{path}.entries[{index}]"
            if entry.weight <= 0:
                findings.append(
                    _finding(
                        "LL1008",
                        "error",
                        "entry weight must be positive",
                        f"{entry_path}.weight",
                    )
                )
            else:
                positive_entries += 1
            if entry.quantity_min <= 0 or entry.quantity_max < entry.quantity_min:
                findings.append(
                    _finding(
                        "LL1009",
                        "error",
                        "quantity must satisfy 1 <= minimum <= maximum",
                        f"{entry_path}.quantity",
                    )
                )
            if entry.kind == "item" and entry.ref not in spec.items:
                findings.append(
                    _finding(
                        "LL1011",
                        "error",
                        f"item reference {entry.ref!r} does not exist",
                        f"{entry_path}.item",
                    )
                )
            if entry.kind == "table" and entry.ref not in spec.tables:
                findings.append(
                    _finding(
                        "LL1012",
                        "error",
                        f"table reference {entry.ref!r} does not exist",
                        f"{entry_path}.table",
                    )
                )
        if not table.replacement and table.draws > positive_entries:
            findings.append(
                _finding(
                    "LL1013",
                    "error",
                    "draws exceeds available entries when replacement is false",
                    f"{path}.draws",
                    draws=table.draws,
                    available=positive_entries,
                )
            )

    findings.extend(_cycle_findings(spec))
    pity_ids = Counter(rule.id for rule in spec.pity)
    for rule_id, count in pity_ids.items():
        if count > 1:
            findings.append(
                _finding(
                    "LL1014",
                    "error",
                    f"pity rule ID {rule_id!r} appears {count} times",
                    "pity",
                )
            )
    for rule in spec.pity:
        path = f"pity.{rule.id}"
        rule_table = spec.tables.get(rule.table)
        if rule_table is None:
            findings.append(
                _finding(
                    "LL1015",
                    "error",
                    f"pity table {rule.table!r} does not exist",
                    f"{path}.table",
                )
            )
        elif rule.entry not in {entry.id for entry in rule_table.entries}:
            findings.append(
                _finding(
                    "LL1016",
                    "error",
                    f"pity entry {rule.entry!r} does not exist in table {rule.table!r}",
                    f"{path}.entry",
                )
            )
        if rule.starts_after < 0 or rule.add_weight_per_miss < 0:
            findings.append(
                _finding(
                    "LL1017",
                    "error",
                    "pity thresholds and added weight cannot be negative",
                    path,
                )
            )
        if rule.guarantee_at is not None and (
            rule.guarantee_at <= 0 or rule.guarantee_at <= rule.starts_after
        ):
            findings.append(
                _finding(
                    "LL1018",
                    "error",
                    "guarantee_at must be positive and greater than starts_after",
                    f"{path}.guarantee_at",
                )
            )

    expectation_ids = Counter(expectation.id for expectation in spec.expectations)
    for expectation_id, count in expectation_ids.items():
        if count > 1:
            findings.append(
                _finding(
                    "LL1019",
                    "error",
                    f"expectation ID {expectation_id!r} appears {count} times",
                    "expectations",
                )
            )
    for index, expectation in enumerate(spec.expectations):
        path = f"expectations[{index}]"
        if (expectation.item is None) == (expectation.tag is None):
            findings.append(
                _finding(
                    "LL1020",
                    "error",
                    "set exactly one of item or tag",
                    path,
                )
            )
            continue
        matches = matching_items(spec, expectation.selector)
        if not matches:
            findings.append(
                _finding(
                    "LL1021",
                    "error",
                    f"selector {expectation.selector!r} matches no items",
                    path,
                )
            )
        for field_name, value in (
            ("min_hit_rate", expectation.min_hit_rate),
            ("max_hit_rate", expectation.max_hit_rate),
        ):
            if value is not None and not 0 <= value <= 1:
                findings.append(
                    _finding(
                        "LL1022",
                        "error",
                        f"{field_name} must be between 0 and 1",
                        f"{path}.{field_name}",
                    )
                )
        if (
            expectation.min_hit_rate is not None
            and expectation.max_hit_rate is not None
            and expectation.min_hit_rate > expectation.max_hit_rate
        ):
            findings.append(
                _finding(
                    "LL1023",
                    "error",
                    "min_hit_rate cannot exceed max_hit_rate",
                    path,
                )
            )
        for field_name, value in (
            ("max_p99_first_hit", expectation.max_p99_first_hit),
            ("max_dry_streak", expectation.max_dry_streak),
        ):
            if value is not None and value < 0:
                findings.append(
                    _finding(
                        "LL1024",
                        "error",
                        f"{field_name} cannot be negative",
                        f"{path}.{field_name}",
                    )
                )

    if spec.simulation.players <= 0 or spec.simulation.rolls_per_player <= 0:
        findings.append(
            _finding(
                "LL1025",
                "error",
                "simulation players and rolls_per_player must be positive",
                "simulation",
            )
        )

    if spec.root in spec.tables:
        reachable_tables, reachable_items = _reachable(spec)
        for table_id in spec.tables.keys() - reachable_tables:
            findings.append(
                _finding(
                    "LL1101",
                    "warning",
                    f"table {table_id!r} is unreachable from root {spec.root!r}",
                    f"tables.{table_id}",
                )
            )
        for item_id in spec.items.keys() - reachable_items:
            findings.append(
                _finding(
                    "LL1102",
                    "warning",
                    f"item {item_id!r} is unreachable from root {spec.root!r}",
                    f"items.{item_id}",
                )
            )
    return tuple(
        sorted(
            findings,
            key=lambda finding: (finding.severity, finding.code, finding.path, finding.message),
        )
    )


def has_errors(findings: tuple[Finding, ...] | list[Finding]) -> bool:
    """Return whether diagnostics contain at least one error."""

    return any(finding.severity == "error" for finding in findings)

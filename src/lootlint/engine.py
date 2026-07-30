"""Deterministic weighted loot runtime with nested tables and pity state."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import MutableMapping, Sequence

from lootlint.models import Drop, Entry, LootSpec, PityRule, RollOutcome, SelectionEvent
from lootlint.prng import StableRandom
from lootlint.validation import has_errors, validate_spec

MAX_NESTING_DEPTH = 64


class InvalidLootSpecError(ValueError):
    """Raised when runtime execution is attempted on an invalid specification."""


class LootEngine:
    """Reference runtime for the versioned LootLint specification."""

    def __init__(self, spec: LootSpec) -> None:
        findings = validate_spec(spec)
        if has_errors(findings):
            summary = "; ".join(
                f"{finding.code} {finding.path}: {finding.message}"
                for finding in findings
                if finding.severity == "error"
            )
            raise InvalidLootSpecError(summary)
        self.spec = spec
        grouped: dict[str, list[PityRule]] = defaultdict(list)
        for rule in spec.pity:
            grouped[rule.table].append(rule)
        self._pity_by_table = {
            table_id: tuple(sorted(rules, key=lambda rule: rule.id))
            for table_id, rules in grouped.items()
        }

    def new_pity_state(self) -> dict[str, int]:
        """Create zeroed mutable pity counters for one independent player."""

        return {rule.id: 0 for rule in self.spec.pity}

    def roll(
        self,
        rng: StableRandom,
        pity_state: MutableMapping[str, int] | None = None,
        *,
        capture: bool = False,
    ) -> RollOutcome:
        """Roll the root table once, mutating the supplied player's pity state."""

        state = pity_state if pity_state is not None else self.new_pity_state()
        drops: list[Drop] = []
        events: list[SelectionEvent] = []
        self._roll_table(
            self.spec.root,
            rng,
            state,
            drops,
            events,
            capture=capture,
            depth=0,
        )
        return RollOutcome(drops=tuple(drops), events=tuple(events))

    def _roll_table(
        self,
        table_id: str,
        rng: StableRandom,
        pity_state: MutableMapping[str, int],
        drops: list[Drop],
        events: list[SelectionEvent],
        *,
        capture: bool,
        depth: int,
    ) -> None:
        if depth >= MAX_NESTING_DEPTH:
            msg = f"nested table depth exceeded {MAX_NESTING_DEPTH}"
            raise RuntimeError(msg)
        table = self.spec.tables[table_id]
        available = list(table.entries)
        for _ in range(table.draws):
            selected, ticket, total_weight, adjusted_weight, before, after = self._select(
                table_id,
                available,
                rng,
                pity_state,
            )
            if capture:
                events.append(
                    SelectionEvent(
                        table=table_id,
                        entry=selected.id,
                        ticket=ticket,
                        total_weight=total_weight,
                        adjusted_weight=adjusted_weight,
                        pity_before=before,
                        pity_after=after,
                    )
                )
            count = rng.randint(selected.quantity_min, selected.quantity_max)
            if selected.kind == "item" and selected.ref is not None:
                drops.append(Drop(item=selected.ref, quantity=count))
            elif selected.kind == "table" and selected.ref is not None:
                for _ in range(count):
                    self._roll_table(
                        selected.ref,
                        rng,
                        pity_state,
                        drops,
                        events,
                        capture=capture,
                        depth=depth + 1,
                    )
            if not table.replacement:
                available.remove(selected)

    def _select(
        self,
        table_id: str,
        entries: Sequence[Entry],
        rng: StableRandom,
        pity_state: MutableMapping[str, int],
    ) -> tuple[Entry, int, int, int, dict[str, int], dict[str, int]]:
        rules = self._pity_by_table.get(table_id, ())
        before = {rule.id: pity_state.get(rule.id, 0) for rule in rules}
        guaranteed = [
            rule
            for rule in rules
            if rule.guarantee_at is not None
            and pity_state.get(rule.id, 0) >= rule.guarantee_at - 1
            and any(entry.id == rule.entry for entry in entries)
        ]
        forced_rule = min(
            guaranteed,
            key=lambda rule: (
                -(
                    pity_state.get(rule.id, 0)
                    - (rule.guarantee_at if rule.guarantee_at is not None else 0)
                ),
                rule.id,
            ),
            default=None,
        )
        adjusted: list[tuple[Entry, int]] = []
        for entry in entries:
            weight = entry.weight
            for rule in rules:
                if rule.entry != entry.id:
                    continue
                misses = pity_state.get(rule.id, 0)
                if misses >= rule.starts_after:
                    boosted_rolls = misses - rule.starts_after + 1
                    weight += boosted_rolls * rule.add_weight_per_miss
            if forced_rule is not None and entry.id != forced_rule.entry:
                weight = 0
            adjusted.append((entry, weight))
        total_weight = sum(weight for _, weight in adjusted)
        if total_weight <= 0:
            msg = f"table {table_id!r} has no selectable weight"
            raise RuntimeError(msg)
        ticket = rng.randbelow(total_weight)
        cursor = 0
        selected_entry: Entry | None = None
        selected_weight = 0
        for entry, weight in adjusted:
            cursor += weight
            if ticket < cursor:
                selected_entry = entry
                selected_weight = weight
                break
        if selected_entry is None:
            msg = f"weighted selection failed for table {table_id!r}"
            raise RuntimeError(msg)
        for rule in rules:
            misses = pity_state.get(rule.id, 0)
            if selected_entry.id == rule.entry:
                pity_state[rule.id] = 0 if rule.reset_on_hit else misses
            else:
                pity_state[rule.id] = misses + 1
        after = {rule.id: pity_state.get(rule.id, 0) for rule in rules}
        return (
            selected_entry,
            ticket,
            total_weight,
            selected_weight,
            before,
            after,
        )

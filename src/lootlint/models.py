"""Typed domain models shared by parsing, simulation, auditing, and reports."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

Severity = Literal["error", "warning", "note"]
EntryKind = Literal["item", "table", "nothing"]


@dataclass(frozen=True, slots=True)
class Item:
    """One concrete reward that can be emitted by the loot engine."""

    id: str
    label: str
    tags: tuple[str, ...] = ()
    value: float | None = None


@dataclass(frozen=True, slots=True)
class Entry:
    """A weighted item, nested table, or explicit no-drop outcome."""

    id: str
    kind: EntryKind
    ref: str | None
    weight: int
    quantity_min: int = 1
    quantity_max: int = 1


@dataclass(frozen=True, slots=True)
class LootTable:
    """A table with one or more weighted entries."""

    id: str
    entries: tuple[Entry, ...]
    draws: int = 1
    replacement: bool = True


@dataclass(frozen=True, slots=True)
class PityRule:
    """Bad-luck mitigation attached to one direct entry in a table."""

    id: str
    table: str
    entry: str
    starts_after: int = 0
    add_weight_per_miss: int = 0
    guarantee_at: int | None = None
    reset_on_hit: bool = True


@dataclass(frozen=True, slots=True)
class Expectation:
    """A project-owned acceptance budget for one item or item tag."""

    id: str
    item: str | None = None
    tag: str | None = None
    min_hit_rate: float | None = None
    max_hit_rate: float | None = None
    max_p99_first_hit: int | None = None
    max_dry_streak: int | None = None
    hard_pity_required: bool = False

    @property
    def selector(self) -> str:
        if self.item is not None:
            return f"item:{self.item}"
        return f"tag:{self.tag}"


@dataclass(frozen=True, slots=True)
class SimulationSettings:
    """Default deterministic workload stored with a loot specification."""

    players: int = 2_000
    rolls_per_player: int = 100
    seed: int = 20_260_730


@dataclass(frozen=True, slots=True)
class LootSpec:
    """Fully parsed and structurally typed loot specification."""

    version: int
    root: str
    items: dict[str, Item]
    tables: dict[str, LootTable]
    pity: tuple[PityRule, ...]
    expectations: tuple[Expectation, ...]
    simulation: SimulationSettings
    fingerprint: str
    source: Path


@dataclass(frozen=True, slots=True)
class Drop:
    """One emitted item and its quantity."""

    item: str
    quantity: int


@dataclass(frozen=True, slots=True)
class SelectionEvent:
    """Inspectable evidence for one weighted selection."""

    table: str
    entry: str
    ticket: int
    total_weight: int
    adjusted_weight: int
    pity_before: dict[str, int]
    pity_after: dict[str, int]


@dataclass(frozen=True, slots=True)
class RollOutcome:
    """Drops and optional weighted-selection evidence for one root roll."""

    drops: tuple[Drop, ...]
    events: tuple[SelectionEvent, ...] = ()


@dataclass(frozen=True, slots=True)
class Finding:
    """A stable diagnostic that can be rendered to console, JSON, or SARIF."""

    code: str
    severity: Severity
    message: str
    path: str
    details: dict[str, object] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class TargetMetrics:
    """Player-experience metrics for one configured expectation."""

    expectation: str
    selector: str
    hit_rolls: int
    hit_rate: float
    hit_rate_ci95_low: float
    hit_rate_ci95_high: float
    first_hit_p50: int
    first_hit_p90: int
    first_hit_p95: int
    first_hit_p99: int
    unreached_players: int
    unreached_rate: float
    max_dry_streak_observed: int
    player_max_dry_streak_p95: int
    player_max_dry_streak_p99: int


@dataclass(frozen=True, slots=True)
class SimulationReport:
    """Deterministic aggregate output for a simulation run."""

    spec_fingerprint: str
    source: str
    players: int
    rolls_per_player: int
    seed: int
    total_rolls: int
    item_roll_hits: dict[str, int]
    item_quantities: dict[str, int]
    item_hit_rates: dict[str, float]
    targets: tuple[TargetMetrics, ...]


@dataclass(frozen=True, slots=True)
class AuditReport:
    """Simulation evidence combined with structural and policy findings."""

    simulation: SimulationReport | None
    findings: tuple[Finding, ...]

    @property
    def passed(self) -> bool:
        return not any(finding.severity == "error" for finding in self.findings)


@dataclass(frozen=True, slots=True)
class ItemDrift:
    """Observed per-roll item-rate change between two paired simulations."""

    item: str
    baseline_rate: float
    candidate_rate: float
    absolute_delta: float


@dataclass(frozen=True, slots=True)
class TargetDrift:
    """Tail-metric change for a shared expectation ID."""

    expectation: str
    baseline_p99: int
    candidate_p99: int
    p99_delta: int
    baseline_hit_rate: float
    candidate_hit_rate: float
    hit_rate_delta: float


@dataclass(frozen=True, slots=True)
class ComparisonReport:
    """Paired-seed regression comparison between two specifications."""

    baseline_fingerprint: str
    candidate_fingerprint: str
    players: int
    rolls_per_player: int
    seed: int
    item_drift: tuple[ItemDrift, ...]
    target_drift: tuple[TargetDrift, ...]
    findings: tuple[Finding, ...]

    @property
    def passed(self) -> bool:
        return not any(finding.severity == "error" for finding in self.findings)


@dataclass(frozen=True, slots=True)
class HuntReceipt:
    """Portable counterexample seed with exact expected outcomes."""

    schema_version: int
    spec_fingerprint: str
    target: str
    seed: int
    rolls: int
    max_dry_streak: int
    outcomes: tuple[dict[str, object], ...]

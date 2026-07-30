# LootLint specification v1

This document defines the executable v1 data contract. The packaged
`lootlint-v1.schema.json` is useful for editor completion; `lootlint validate` additionally checks
cross-references, graph cycles, reachability, and pity targets.

Both UTF-8 TOML and JSON are accepted. Their decoded object shapes are equivalent. A source file is
limited to 5 MiB.

## Top level

| Key | Required | Meaning |
| --- | --- | --- |
| `version` | yes | Must be integer `1` |
| `root` | yes | ID of the table executed once per root roll |
| `items` | yes | Map of concrete reward IDs to metadata |
| `tables` | yes | Map of weighted table IDs to behavior |
| `pity` | no | Map or array of bad-luck protection rules |
| `expectations` | no | Project-owned simulation budgets |
| `simulation` | no | Default deterministic workload |

Unknown keys are rejected by the JSON Schema. The Python parser also rejects wrong primitive
types rather than coercing strings or floats into integers.

## Items

```toml
[items.starforged_blade]
label = "Starforged Blade"
tags = ["equipment", "legendary"]
value = 500
```

`label` defaults to the item ID. `tags` defaults to an empty list. `value` is optional metadata;
it does not alter selection. An item is emitted only through a reachable table entry.

## Tables and entries

```toml
[tables.boss_chest]
draws = 2
replacement = false

[[tables.boss_chest.entries]]
id = "blade"
item = "starforged_blade"
weight = 5

[[tables.boss_chest.entries]]
id = "materials"
table = "crafting_pool"
weight = 25
quantity = [1, 3]

[[tables.boss_chest.entries]]
id = "empty"
nothing = true
weight = 70
```

`draws` defaults to `1`; `replacement` defaults to `true`. Each entry must set exactly one of:

- `item`: emit a concrete item;
- `table`: execute the referenced table;
- `nothing = true`: select a deliberate no-drop outcome.

`weight` is a positive integer. The probability of an entry at a selection is its adjusted weight
divided by the total adjusted weight of currently eligible entries. Integer tickets avoid
floating-point boundary behavior.

`quantity` is either a positive integer or an inclusive `[minimum, maximum]` pair. It defaults to
`1`. Quantity on a nested-table entry multiplies the quantities emitted by that nested execution.
For `replacement = false`, a selected direct entry is removed for the remaining draws of that
table execution; nested tables manage their own replacement state.

Entry `id` is required when a pity rule targets that entry. Otherwise it defaults to the referenced
item/table ID or `nothing_N`.

Nested table references form a directed graph. Cycles are invalid.

## Pity rules

TOML commonly uses an ID-keyed map:

```toml
[pity.legendary_bad_luck_protection]
table = "boss_chest"
entry = "legendary"
starts_after = 12
add_weight_per_miss = 5
guarantee_at = 30
reset_on_hit = true
```

JSON may use the same object form or an array whose entries carry `id`.

Each rule tracks consecutive root rolls in which the targeted direct entry did not produce a
selection. Before a selection:

1. if the miss counter is at least `guarantee_at - 1`, the targeted entry is the only eligible
   choice;
2. otherwise, after `starts_after` misses, its adjusted weight gains
   `(misses - starts_after + 1) * add_weight_per_miss`;
3. after a hit, the counter returns to zero when `reset_on_hit = true`;
4. after a miss, the counter increments.

Defaults are `starts_after = 0`, `add_weight_per_miss = 0`, no hard guarantee, and
`reset_on_hit = true`. A guarantee must be greater than `starts_after`.

A rule targets one direct entry. When that entry references a nested table, any emitted item from
the nested branch counts as the rule hit. A selector's `hard_pity_required` budget is covered only
when the guaranteed entry can yield at least one selected item.

## Expectations

```toml
[[expectations]]
id = "legendary-access"
tag = "legendary"
min_hit_rate = 0.04
max_p99_first_hit = 30
max_dry_streak = 29
hard_pity_required = true
```

Set exactly one selector:

- `item = "item_id"` for one item;
- `tag = "tag_name"` for all items with a tag.

Every supplied field becomes a failing audit gate:

| Field | Gate |
| --- | --- |
| `min_hit_rate` | observed per-root-roll hit rate must be at least this value |
| `max_hit_rate` | observed per-root-roll hit rate must be at most this value |
| `max_p99_first_hit` | nearest-rank player first-hit p99 must not exceed this roll count |
| `max_dry_streak` | longest observed consecutive miss streak must not exceed this count |
| `hard_pity_required` | a reachable hard-pity rule must cover the selector |

A player who never hits within the configured workload receives a first-hit value of
`rolls_per_player + 1`. Budgets therefore need a workload long enough to observe the promised
behavior. Rates are observations from deterministic simulation, not analytic probability proofs.

## Simulation settings

```toml
[simulation]
players = 2000
rolls_per_player = 120
seed = 20260730
```

Defaults are 2,000 players, 100 rolls per player, and seed 20,260,730. CLI flags override the
workload without modifying the source fingerprint. Each player receives an independently derived
random stream. See [DETERMINISM.md](DETERMINISM.md).

## Canonical fingerprint

The decoded source object is serialized as sorted, compact UTF-8 JSON and hashed with SHA-256.
Whitespace and object-key order do not affect the fingerprint. Array order, including table entry
order, is semantically significant and does affect it.

## Complete examples

- [`examples/roguelike/loot.toml`](../examples/roguelike/loot.toml): nested pools, quantities,
  soft/hard pity, and passing budgets.
- [`examples/raid-chest/loot.json`](../examples/raid-chest/loot.json): JSON and sampling without
  replacement.
- [`examples/broken-pity/loot.toml`](../examples/broken-pity/loot.toml): intentional CI failure.
- [`examples/roguelike/loot-nerfed.toml`](../examples/roguelike/loot-nerfed.toml): paired
  regression candidate.

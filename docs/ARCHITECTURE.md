# Architecture

LootLint keeps one executable semantics path from source data to evidence. The CLI does not
reimplement selection logic.

```mermaid
flowchart LR
    S["TOML / JSON"] --> P["parser.py"]
    P --> M["Frozen domain models"]
    M --> V["validation.py"]
    M --> E["engine.py"]
    E --> A["analysis.py"]
    A --> U["audit.py"]
    A --> C["compare.py"]
    E --> H["hunt.py"]
    U --> R["reporting.py"]
    C --> R
    H --> X["Receipt + replay"]
    R --> O["Console / JSON / Markdown / HTML / SARIF"]
    V --> R
```

## Module responsibilities

| Module | Responsibility | Deliberately excludes |
| --- | --- | --- |
| `parser.py` | Decode bounded UTF-8 TOML/JSON, build typed models, fingerprint source | selection and policy |
| `validation.py` | Graph/reference checks and stable structural diagnostics | random sampling |
| `prng.py` | Stable 64-bit seed derivation and unbiased integer sampling | game policy |
| `engine.py` | Execute tables, quantities, replacement, pity, and capture selection events | population aggregation |
| `analysis.py` | Run independent players and aggregate rates, confidence intervals, first-hit and dry tails | deciding acceptable thresholds |
| `audit.py` | Apply only budgets declared by the project | hidden opinions about balance |
| `compare.py` | Paired-seed baseline/candidate drift | unpaired historical analytics |
| `hunt.py` | Search a seed and produce/replay an exact receipt | minimizing or mutating a spec |
| `reporting.py` | Render deterministic evidence formats | network transport |
| `cli.py` | Bound inputs, map commands to library calls, preserve exit semantics | alternate runtime behavior |

## State model

`LootEngine` owns one player's pity counters and random stream. A simulation constructs a fresh
engine for every derived player seed, preventing one player's outcome from changing another's.
One root roll can recursively execute tables and emit multiple drops.

Every weighted choice can record a `SelectionEvent`:

- table and entry ID;
- integer ticket and total adjusted weight;
- complete adjusted weight vector;
- pity counters before and after selection.

The event data is what makes a replay receipt stronger than a seed-only bug report.

## Error boundaries

Parsing errors become `LL0001`. Structural errors prevent the engine from running. Warnings such as
unreachable content remain reportable but do not fail an audit. Budget findings are errors and
produce exit code `1`; invalid command arguments produce exit code `2`.

The CLI caps simulation at 50 million root rolls and hunting at 10 million root rolls. The library
API is intentionally not a security boundary for trusted in-process callers.

## Extension seams

New report formats should consume immutable report dataclasses. New policy gates belong in
`audit.py`, not the engine. New selection semantics require a specification version decision,
golden vectors, fixtures, and replay-compatibility documentation.

The reference runtime is suitable for CI and QA evidence. Engines can consume the same JSON data
contract or implement an adapter, but a separate implementation should run shared golden fixtures
before claiming equivalence.

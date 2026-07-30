# Determinism and replay contract

LootLint makes runs reproducible so a design review, CI job, and bug report can discuss the same
selection sequence.

## Stable inputs

For LootLint 0.1.x, these are compatibility surfaces:

- SplitMix64 mixing constants and unsigned 64-bit wraparound;
- `derive_seed(base_seed, player_index)` behavior;
- rejection sampling used by `randbelow`;
- declared table-entry order;
- inclusive quantity sampling;
- when pity weight is added, guaranteed, incremented, and reset;
- receipt schema version `1` and selection-event fields;
- nearest-rank percentile calculation.

Golden vectors in `tests/test_engine.py` detect accidental PRNG or derivation changes.

## Player streams

The simulation does not consume one global stream. For player index `i`, it derives a stream seed
from the base seed and `i`. Adding more rolls for one player therefore cannot perturb a different
player. Adding more players preserves all earlier player streams.

## Integer selection

For eligible adjusted weights `[w0, w1, ...]`, the engine draws an unbiased integer ticket in
`[0, sum(weights))` and walks entries in declared order. No floating-point probability comparison
determines the selected boundary.

## Reports

JSON keys are sorted. Markdown, HTML, and SVG demo reports include no wall-clock value, random
identifier, remote asset, or telemetry field. The source fingerprint is canonical SHA-256. Running
`python scripts/demo.py --check` compares the committed bytes.

Release packaging sets `SOURCE_DATE_EPOCH`, writes example ZIP entries with a fixed timestamp and
permission mode, and computes SHA-256 checksums. `scripts/release_check.py` packages twice and
requires every asset hash to match.

## Replay receipts

A receipt stores:

- receipt schema version;
- specification fingerprint;
- target selector;
- seed and root-roll count;
- observed maximum dry streak;
- every roll's drops and complete selection trace.

`lootlint replay` first rejects a fingerprint mismatch, then re-executes the seed and compares the
expected and actual trace. It detects a changed item, quantity, ticket, adjusted weight, or pity
transition.

## Compatibility limits

Determinism is defined for the same LootLint behavior version and decoded specification. A future
change to selection semantics may require a new specification or receipt version. A stable seed is
not a cryptographic commitment and SplitMix64 is not suitable for adversarial gambling or secret
outcomes.

Python's TOML/JSON decoding and integer arithmetic are cross-platform for this data shape. File
paths appear only as source labels and do not affect random choices.

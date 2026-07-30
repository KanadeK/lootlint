# LootLint v0.1.0

LootLint v0.1.0 turns loot behavior into executable, reviewable evidence. It ships a
cross-engine TOML/JSON contract, a reference runtime, deterministic player simulation,
project-owned CI budgets, paired regression, counterexample seed search, and exact trace replay.

## Try it

```console
pipx install lootlint-0.1.0-py3-none-any.whl
lootlint audit examples/roguelike/loot.toml
```

The release includes:

- a universal Python wheel and source distribution;
- a standalone example/specification bundle;
- a real self-contained HTML report and SVG summary;
- `SHA256SUMS.txt` for every downloadable asset.

Python 3.11, 3.12, and 3.13 are supported. There are no runtime dependencies or network calls.

See [ACCEPTANCE.md](docs/ACCEPTANCE.md) for the release gate and
[TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md) for failure recovery.

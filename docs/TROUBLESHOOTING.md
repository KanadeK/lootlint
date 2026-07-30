# Troubleshooting and repair playbook

Start with the first failing command. Repair that class of failure, then rerun the complete
`uv run python scripts/verify.py` gate.

## `uv sync` cannot resolve or write its cache

Check connectivity and uv:

```console
uv --version
uv cache dir
uv sync --all-groups
```

On a restricted Windows profile, set a repository-local cache for the current shell:

```powershell
$env:UV_CACHE_DIR = "$PWD\.uv-cache"
uv sync --all-groups
```

Do not commit `.uv-cache`; it is ignored.

If Python 3.11 on Windows reports `ModuleNotFoundError: lootlint` from a checkout whose path
contains non-ASCII characters, install the project non-editably:

```console
uv sync --all-groups --no-editable
uv run lootlint --version
```

Python 3.11 reads editable `.pth` files using the active Windows locale, which can corrupt an
otherwise valid UTF-8 source path. A non-editable install puts package files directly in the
environment and avoids that path-decoding boundary. Rerun the sync command after source edits.

## Formatting, lint, or typing fails

```console
uv run ruff format .
uv run ruff check . --fix
uv run mypy src scripts
```

Review automated fixes, add explicit types rather than broad ignores, then run
`uv run python scripts/verify.py`.

## Coverage is below 90%

```console
uv run pytest --cov=lootlint --cov-report=term-missing
```

The `Missing` column identifies branches without evidence. Add a focused behavioral test; do not
lower the threshold or exclude runtime code to hide a gap.

## `LL0001` or structural `LL10xx` appears

Export the schema and validate the logical paths printed by LootLint:

```console
uv run lootlint schema --output lootlint-v1.schema.json
uv run lootlint validate path/to/loot.toml --format json
```

Common repairs are setting exactly one of `item`, `table`, or `nothing`; giving every weight a
positive integer; correcting an item/table ID; removing a nested-table cycle; and assigning an
explicit entry ID before targeting it with pity. See [RULES.md](RULES.md).

## A healthy audit returns `LL20xx`

First reproduce with the workload and seed stored in the spec:

```console
uv run lootlint audit path/to/loot.toml --format html --output audit.html
```

Then decide which of three facts is wrong:

1. implementation data—repair weight, nested route, or pity target;
2. declared product budget—change it only with an explicit design decision;
3. evidence workload—increase players/rolls when it is too small to measure the promised tail.

Do not change the seed repeatedly until a gate happens to pass. Compare intentional data changes:

```console
uv run lootlint compare baseline.toml candidate.toml --players 2000 --rolls 120 --max-rate-delta 0.005 --max-p99-delta 2
```

## Hunt finds no counterexample

Exit `1` means no searched seed met the threshold, not that no such seed exists. Confirm the target
selector, then increase the bounded search or lower the requested streak:

```console
uv run lootlint hunt loot.toml --target tag:legendary --min-misses 40 --seeds 5000 --rolls 80
```

The CLI refuses searches above 10 million root rolls. Narrow the investigation instead of
disabling the cap.

## Replay fails

Run:

```console
uv run lootlint replay loot.toml counterexample.json
```

A fingerprint mismatch means the receipt belongs to different decoded source data. Restore that
exact specification or hunt a new receipt. An outcome mismatch with the same fingerprint signals
a runtime compatibility change; run `uv run pytest tests/test_engine.py tests/test_compare_hunt.py`
and inspect [DETERMINISM.md](DETERMINISM.md). Do not silently refresh a long-lived golden receipt.

## Demo check fails

```console
uv run python scripts/demo.py
git diff -- docs/assets
uv run python scripts/demo.py --check
```

Commit regenerated artifacts only when the metric or rendering change is intended. The report
must remain self-contained and free of wall-clock data.

## Packaging is not reproducible

```console
uv run python scripts/package_release.py
```

Save the first `SHA256SUMS.txt`, run the command again, and compare. Typical causes are timestamps,
filesystem iteration order, generated identifiers, or changing documentation. Release assets must
derive only from committed bytes and the fixed packaging epoch.

## Clean-wheel install fails

Inspect the wheel:

```console
python -m zipfile -l release/lootlint-0.1.0-py3-none-any.whl
```

Confirm that `lootlint/schema/lootlint-v1.schema.json`, both presets, and `py.typed` are present.
Then rebuild with `uv run python scripts/package_release.py`.

## Pre-release gate reports a dirty tree

```console
git status --short
git diff
git diff --staged
```

Commit only intended source changes. Generated `release/`, `dist/`, coverage output, environments,
and caches are ignored. Never bypass `--allow-dirty` for a public release.

## GitHub authentication or push fails

```console
gh auth status
gh auth login -h github.com --web
git remote -v
```

Authenticate the intended account, retry the smallest read-only query, and only then push. An old
successful login is not evidence that the current token works.

## A workflow or Release fails online

```console
gh run list --repo KanadeK/lootlint --limit 10
gh run view RUN_ID --repo KanadeK/lootlint --log-failed
gh release view v0.1.0 --repo KanadeK/lootlint
```

Repair the source workflow rather than manually replacing one artifact. For a bad v0.1.0 asset,
build from the exact tagged commit, compare local hashes, upload the corrected asset, and repeat the
downloaded-hash audit before announcing completion.

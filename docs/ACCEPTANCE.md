# Acceptance and release gate

Run commands from the repository root with Python 3.11+ and uv. Commands are intentionally
copy-pasteable; no account or network service is required after dependencies are installed.

## 1. Install the locked development environment

```console
uv sync --all-groups
uv run lootlint --version
```

Expected version: `lootlint 0.1.0`.

## 2. Prove positive and negative behavior

```console
uv run lootlint validate examples/roguelike/loot.toml
uv run lootlint audit examples/roguelike/loot.toml
uv run lootlint audit examples/broken-pity/loot.toml --players 300 --rolls 80
```

The first two commands must exit `0`. The broken fixture must exit `1` and include `LL2001`,
`LL2003`, `LL2004`, and `LL2005`. A negative fixture exiting `0` is a release failure.

## 3. Prove regression detection

```console
uv run lootlint compare examples/roguelike/loot.toml examples/roguelike/loot-nerfed.toml --players 500 --rolls 100 --max-rate-delta 0.01 --max-p99-delta 5
```

Expected exit code: `1`, with both `LL3001` and `LL3002`.

## 4. Prove counterexample replay

```console
uv run lootlint hunt examples/broken-pity/loot.toml --target tag:legendary --min-misses 60 --seeds 10 --rolls 80 --output counterexample.json
uv run lootlint replay examples/broken-pity/loot.toml counterexample.json
```

Both commands must exit `0`. Replay output must report the stored seed and exact outcome count.
Changing the specification or any stored outcome must make replay fail.

## 5. Run the complete development gate

```console
uv run python scripts/verify.py
```

This runs formatting, lint, strict typing, secret scanning, all tests with at least 90% branch
coverage, committed demo-byte comparison, passing behavior, intentional failing behavior, paired
regression, hunt, and replay.

## 6. Build release assets

```console
uv run python scripts/package_release.py
```

Expected files under `release/`:

- `lootlint-0.1.0-py3-none-any.whl`
- `lootlint-0.1.0.tar.gz`
- `lootlint-v0.1.0-examples.zip`
- `lootlint-v0.1.0-demo-report.html`
- `lootlint-v0.1.0-demo-report.svg`
- `SHA256SUMS.txt`

Every non-checksum asset must have one SHA-256 line.

## 7. Run the clean pre-release gate

Commit intended source and documentation first, then run:

```console
uv run python scripts/release_check.py
```

The gate requires:

- a clean worktree;
- matching expected author and committer;
- no `Co-authored-by` trailer;
- expected contributor shortlog;
- all development checks;
- two independent package runs with identical asset hashes;
- required package data inside the wheel;
- installation into a fresh virtual environment with `--no-index`;
- a successful audit using only the installed wheel.

Expected final line begins `Release check passed`.

## 8. Online release verification

After pushing and tagging `v0.1.0`, verify:

```console
gh auth status
gh repo view KanadeK/lootlint --json visibility,url,defaultBranchRef
gh run list --repo KanadeK/lootlint --limit 10
gh release view v0.1.0 --repo KanadeK/lootlint
gh api repos/KanadeK/lootlint/contributors
```

Required state:

- repository visibility is `PUBLIC` and default branch is `main`;
- CI, Security, Release, and Pages workflows are successful;
- the Release is published and contains all six assets;
- downloaded asset hashes match `SHA256SUMS.txt`;
- contributor history contains only the intended author for v0.1.0;
- the Pages report loads from `https://kanadek.github.io/lootlint/`.

If any step differs, do not claim the release is complete. Use
[TROUBLESHOOTING.md](TROUBLESHOOTING.md).

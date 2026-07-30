# Contributing to LootLint

Thank you for helping make loot behavior easier to test. Small, reviewable changes with a
sanitized table and explicit expected selection semantics are the most useful.

## Set up

```console
git clone https://github.com/KanadeK/lootlint.git
cd lootlint
uv sync --all-groups
uv run python scripts/verify.py
```

Python 3.11 or newer and uv are required. Runtime code must stay dependency-free unless a proposal
demonstrates that the capability cannot be implemented safely in the standard library.

## Make a change

1. Open an issue for new specification semantics because v1 behavior is a compatibility contract.
2. Add focused tests, including a negative or boundary case.
3. Update the specification, rule catalog, and determinism notes when behavior changes.
4. Run `uv run python scripts/demo.py` if report metrics or rendering changed.
5. Run `uv run python scripts/verify.py`.

Generated demo artifacts are committed intentionally. `scripts/demo.py --check` must reproduce
them byte for byte.

## Pull request checklist

- The change executes real behavior rather than adding an inactive option.
- New failure modes use a stable rule ID and a tested non-zero exit code.
- User-controlled text is escaped in HTML and no input triggers code execution.
- Golden vectors are updated only when a deliberate determinism version change is documented.
- Documentation includes a working command and recovery guidance.

Do not include proprietary item names, production economy data, credentials, or player data in
issues or fixtures. By contributing, you agree that your work is licensed under the MIT License.

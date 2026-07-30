# Repository guide

- Keep the runtime dependency-free and compatible with Python 3.11 through 3.13.
- Treat specification semantics, SplitMix64 output, player-seed derivation, entry order, and replay
  receipt fields as compatibility surfaces.
- Use `uv run python scripts/verify.py` for the normal gate.
- Use `uv run python scripts/release_check.py` only from a clean committed tree.
- Update tests and relevant docs with behavior changes.
- Do not weaken or remove a negative fixture merely to make the gate green.
- Generated files under `docs/assets/` must match `uv run python scripts/demo.py --check`.

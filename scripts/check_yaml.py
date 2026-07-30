"""Parse repository YAML and require immutable external Action references."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).parents[1]
ACTION_SHA = re.compile(r"^[^./][^@]*@[0-9a-f]{40}$")


def _uses_values(value: Any) -> list[str]:
    if isinstance(value, dict):
        results: list[str] = []
        for key, child in value.items():
            if key == "uses" and isinstance(child, str):
                results.append(child)
            results.extend(_uses_values(child))
        return results
    if isinstance(value, list):
        results = []
        for child in value:
            results.extend(_uses_values(child))
        return results
    return []


def main() -> int:
    paths = [
        ROOT / "action.yml",
        ROOT / ".github" / "dependabot.yml",
        *sorted((ROOT / ".github" / "workflows").glob("*.yml")),
        *sorted((ROOT / ".github" / "ISSUE_TEMPLATE").glob("*.yml")),
    ]
    failures: list[str] = []
    for path in paths:
        try:
            data = yaml.safe_load(path.read_text(encoding="utf-8"))
        except (OSError, yaml.YAMLError) as exc:
            failures.append(f"{path.relative_to(ROOT)}: {exc}")
            continue
        if not isinstance(data, dict):
            failures.append(f"{path.relative_to(ROOT)}: top level must be a mapping")
            continue
        for reference in _uses_values(data):
            if reference.startswith("./") or ACTION_SHA.fullmatch(reference):
                continue
            failures.append(
                f"{path.relative_to(ROOT)}: external action is not pinned to a commit: {reference}"
            )
    if failures:
        print("YAML gate failed:")
        for failure in failures:
            print(f"  {failure}")
        return 1
    print(f"YAML gate passed: {len(paths)} files, immutable external Actions")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Assemble the static GitHub Pages artifact from committed evidence."""

from __future__ import annotations

import shutil
from pathlib import Path

ROOT = Path(__file__).parents[1]
SITE = ROOT / "site"


def _within_root(path: Path) -> Path:
    resolved = path.resolve()
    if ROOT.resolve() not in resolved.parents:
        msg = f"refusing to modify path outside repository: {resolved}"
        raise RuntimeError(msg)
    return resolved


def main() -> int:
    target = _within_root(SITE)
    if target.exists():
        shutil.rmtree(target)
    target.mkdir(parents=True)
    sources = {
        ROOT / "docs" / "assets" / "demo-report.html": target / "index.html",
        ROOT / "docs" / "assets" / "demo-report.json": target / "demo-report.json",
        ROOT / "docs" / "assets" / "demo-report.md": target / "demo-report.md",
        ROOT / "docs" / "assets" / "demo-report.svg": target / "demo-report.svg",
        ROOT / "docs" / "SPECIFICATION.md": target / "SPECIFICATION.md",
        ROOT / "docs" / "RESEARCH.md": target / "RESEARCH.md",
        ROOT / "src" / "lootlint" / "schema" / "lootlint-v1.schema.json": (
            target / "lootlint-v1.schema.json"
        ),
    }
    missing = [source for source in sources if not source.is_file()]
    if missing:
        names = ", ".join(str(path.relative_to(ROOT)) for path in missing)
        msg = f"Pages source files are missing: {names}"
        raise RuntimeError(msg)
    for source, destination in sources.items():
        shutil.copyfile(source, destination)
    (target / ".nojekyll").touch()
    print(f"Pages artifact: {len(sources) + 1} files in {target.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

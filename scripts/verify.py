"""Run the complete local quality and behavior gate."""

from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).parents[1]
PYTHON = sys.executable


def run(label: str, command: list[str], *, expected: int = 0) -> None:
    print(f"\n[{label}] {' '.join(command)}")
    result = subprocess.run(command, cwd=ROOT, check=False)
    if result.returncode != expected:
        msg = (
            f"{label} returned {result.returncode}; expected {expected}. "
            "See docs/TROUBLESHOOTING.md."
        )
        raise RuntimeError(msg)


def main() -> int:
    run("format", [PYTHON, "-m", "ruff", "format", "--check", "."])
    run("lint", [PYTHON, "-m", "ruff", "check", "."])
    run("types", [PYTHON, "-m", "mypy", "src", "scripts"])
    run("yaml", [PYTHON, "scripts/check_yaml.py"])
    run("secrets", [PYTHON, "scripts/secret_scan.py"])
    run(
        "tests",
        [
            PYTHON,
            "-m",
            "pytest",
            "--cov=lootlint",
            "--cov-report=term-missing",
            "--cov-report=xml:coverage.xml",
        ],
    )
    run("demo-determinism", [PYTHON, "scripts/demo.py", "--check"])
    run("pages-assembly", [PYTHON, "scripts/build_pages.py"])
    run(
        "healthy-audit",
        [
            PYTHON,
            "-m",
            "lootlint",
            "audit",
            "examples/roguelike/loot.toml",
        ],
    )
    run(
        "broken-audit",
        [
            PYTHON,
            "-m",
            "lootlint",
            "audit",
            "examples/broken-pity/loot.toml",
            "--players",
            "300",
            "--rolls",
            "80",
        ],
        expected=1,
    )
    run(
        "regression-gate",
        [
            PYTHON,
            "-m",
            "lootlint",
            "compare",
            "examples/roguelike/loot.toml",
            "examples/roguelike/loot-nerfed.toml",
            "--players",
            "500",
            "--rolls",
            "100",
            "--max-rate-delta",
            "0.01",
            "--max-p99-delta",
            "5",
        ],
        expected=1,
    )
    with tempfile.TemporaryDirectory(prefix="lootlint-verify-") as temporary:
        receipt = Path(temporary) / "counterexample.json"
        run(
            "counterexample-hunt",
            [
                PYTHON,
                "-m",
                "lootlint",
                "hunt",
                "examples/broken-pity/loot.toml",
                "--target",
                "tag:legendary",
                "--min-misses",
                "60",
                "--seeds",
                "10",
                "--rolls",
                "80",
                "--output",
                str(receipt),
            ],
        )
        run(
            "receipt-replay",
            [
                PYTHON,
                "-m",
                "lootlint",
                "replay",
                "examples/broken-pity/loot.toml",
                str(receipt),
            ],
        )
    print("\nVerification passed: quality, behavior, negative fixtures, and replay.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

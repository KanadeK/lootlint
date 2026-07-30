"""Pre-release gate: source, history, reproducibility, package, and clean install."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import tomllib
import venv
import zipfile
from pathlib import Path

ROOT = Path(__file__).parents[1]
RELEASE = ROOT / "release"
EXPECTED_NAME = "KanadeK"
EXPECTED_EMAIL = "121669563+KanadeK@users.noreply.github.com"
REQUIRED_FILES = [
    "README.md",
    "README.zh-CN.md",
    "LICENSE",
    "CHANGELOG.md",
    "RELEASE_NOTES.md",
    "CONTRIBUTING.md",
    "CODE_OF_CONDUCT.md",
    "SECURITY.md",
    "docs/ACCEPTANCE.md",
    "docs/TROUBLESHOOTING.md",
    ".github/workflows/ci.yml",
    ".github/workflows/security.yml",
    ".github/workflows/release.yml",
    "action.yml",
]
PLACEHOLDERS = re.compile(r"\b(?:TBD|TODO|FIXME|CHANGEME)\b|example\.com", re.IGNORECASE)


def _run(command: list[str], *, capture: bool = False) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        command,
        cwd=ROOT,
        check=True,
        text=True,
        encoding="utf-8",
        capture_output=capture,
    )


def _hashes() -> dict[str, str]:
    return {
        path.name: hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(RELEASE.iterdir())
        if path.is_file()
    }


def _check_metadata() -> str:
    with (ROOT / "pyproject.toml").open("rb") as handle:
        project = tomllib.load(handle)["project"]
    version = str(project["version"])
    init_text = (ROOT / "src" / "lootlint" / "__init__.py").read_text(encoding="utf-8")
    if f'__version__ = "{version}"' not in init_text:
        msg = "pyproject version and lootlint.__version__ differ"
        raise RuntimeError(msg)
    missing = [path for path in REQUIRED_FILES if not (ROOT / path).is_file()]
    if missing:
        msg = f"required release files missing: {', '.join(missing)}"
        raise RuntimeError(msg)
    for path in ROOT.rglob("*"):
        if not path.is_file() or any(
            part in {".git", ".venv", ".uv-cache", "release", "dist"}
            for part in path.relative_to(ROOT).parts
        ):
            continue
        if path == Path(__file__):
            continue
        if path.suffix.lower() not in {".md", ".py", ".toml", ".yml", ".yaml"}:
            continue
        text = path.read_text(encoding="utf-8")
        match = PLACEHOLDERS.search(text)
        if match:
            msg = f"unfinished placeholder {match.group(0)!r} in {path.relative_to(ROOT)}"
            raise RuntimeError(msg)
    return version


def _check_git(*, allow_dirty: bool) -> None:
    status = _run(["git", "status", "--porcelain=v1"], capture=True).stdout.strip()
    if status and not allow_dirty:
        msg = f"working tree is not clean:\n{status}"
        raise RuntimeError(msg)
    identity = (
        _run(
            ["git", "log", "-1", "--format=%an%x00%ae%x00%cn%x00%ce"],
            capture=True,
        )
        .stdout.strip()
        .split("\x00")
    )
    if identity != [EXPECTED_NAME, EXPECTED_EMAIL, EXPECTED_NAME, EXPECTED_EMAIL]:
        msg = f"unexpected HEAD author/committer identity: {identity}"
        raise RuntimeError(msg)
    messages = _run(["git", "log", "--format=%B"], capture=True).stdout
    if "Co-authored-by:" in messages:
        msg = "Co-authored-by trailer found in repository history"
        raise RuntimeError(msg)
    shortlog = _run(["git", "shortlog", "-sne", "HEAD"], capture=True).stdout.strip()
    if EXPECTED_NAME not in shortlog or EXPECTED_EMAIL not in shortlog:
        msg = f"unexpected contributor shortlog: {shortlog}"
        raise RuntimeError(msg)
    print(f"Git hygiene passed: {shortlog}")


def _check_wheel(version: str) -> None:
    wheel = RELEASE / f"lootlint-{version}-py3-none-any.whl"
    if not wheel.is_file():
        msg = f"wheel missing: {wheel.name}"
        raise RuntimeError(msg)
    with zipfile.ZipFile(wheel) as archive:
        names = set(archive.namelist())
    required = {
        "lootlint/presets/roguelike.toml",
        "lootlint/presets/gacha.toml",
        "lootlint/schema/lootlint-v1.schema.json",
        "lootlint/py.typed",
    }
    if not required <= names:
        msg = f"wheel is missing package data: {sorted(required - names)}"
        raise RuntimeError(msg)


def _clean_install(version: str) -> None:
    wheel = RELEASE / f"lootlint-{version}-py3-none-any.whl"
    with tempfile.TemporaryDirectory(prefix="lootlint-wheel-") as temporary:
        environment = Path(temporary) / "venv"
        venv.EnvBuilder(with_pip=True).create(environment)
        python = (
            environment / "Scripts" / "python.exe"
            if sys.platform == "win32"
            else environment / "bin" / "python"
        )
        _run(
            [
                str(python),
                "-m",
                "pip",
                "install",
                "--no-index",
                str(wheel),
            ]
        )
        version_result = _run(
            [str(python), "-m", "lootlint", "--version"],
            capture=True,
        ).stdout.strip()
        if version_result != f"lootlint {version}":
            msg = f"clean install reported unexpected version: {version_result}"
            raise RuntimeError(msg)
        _run(
            [
                str(python),
                "-m",
                "lootlint",
                "audit",
                str(ROOT / "examples" / "roguelike" / "loot.toml"),
                "--players",
                "100",
                "--rolls",
                "40",
            ]
        )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--allow-dirty",
        action="store_true",
        help="development-only: skip the clean worktree requirement",
    )
    args = parser.parse_args()
    version = _check_metadata()
    if os.environ.get("GITHUB_REF_TYPE") == "tag":
        expected_tag = f"v{version}"
        actual_tag = os.environ.get("GITHUB_REF_NAME")
        if actual_tag != expected_tag:
            msg = f"release tag {actual_tag!r} does not match project version {expected_tag!r}"
            raise RuntimeError(msg)
    _check_git(allow_dirty=args.allow_dirty)
    _run([sys.executable, "scripts/verify.py"])
    _run([sys.executable, "scripts/package_release.py"])
    first = _hashes()
    _run([sys.executable, "scripts/package_release.py"])
    second = _hashes()
    if first != second:
        changes = {
            name: {"first": first.get(name), "second": second.get(name)}
            for name in sorted(first.keys() | second.keys())
            if first.get(name) != second.get(name)
        }
        msg = f"release assets are not reproducible:\n{json.dumps(changes, indent=2)}"
        raise RuntimeError(msg)
    _check_wheel(version)
    _clean_install(version)
    print(
        f"Release check passed: v{version}, {len(second)} reproducible assets, clean wheel install."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

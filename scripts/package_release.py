"""Build deterministic release assets and SHA-256 checksums."""

from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).parents[1]
DIST = ROOT / "dist"
RELEASE = ROOT / "release"
VERSION = "0.1.0"
SOURCE_DATE_EPOCH = "1785369600"
ZIP_TIMESTAMP = (2026, 7, 30, 0, 0, 0)


def _within_root(path: Path) -> Path:
    resolved = path.resolve()
    if ROOT.resolve() not in resolved.parents:
        msg = f"refusing to modify path outside repository: {resolved}"
        raise RuntimeError(msg)
    return resolved


def _reset_directory(path: Path) -> None:
    target = _within_root(path)
    if target.exists():
        shutil.rmtree(target)
    target.mkdir(parents=True)


def _zip_write(archive: zipfile.ZipFile, source: Path, name: str) -> None:
    info = zipfile.ZipInfo(name.replace("\\", "/"), date_time=ZIP_TIMESTAMP)
    info.compress_type = zipfile.ZIP_DEFLATED
    info.external_attr = 0o100644 << 16
    archive.writestr(info, source.read_bytes())


def _example_bundle(target: Path) -> None:
    files = [
        *sorted((ROOT / "examples").rglob("*")),
        ROOT / "README.md",
        ROOT / "README.zh-CN.md",
        ROOT / "docs" / "SPECIFICATION.md",
        ROOT / "docs" / "ACCEPTANCE.md",
        ROOT / "docs" / "TROUBLESHOOTING.md",
        ROOT / "src" / "lootlint" / "schema" / "lootlint-v1.schema.json",
    ]
    with zipfile.ZipFile(target, "w") as archive:
        for source in files:
            if not source.is_file():
                continue
            if source.is_relative_to(ROOT / "src" / "lootlint" / "schema"):
                name = f"schema/{source.name}"
            else:
                name = source.relative_to(ROOT).as_posix()
            _zip_write(archive, source, name)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> int:
    _reset_directory(DIST)
    _reset_directory(RELEASE)
    environment = os.environ.copy()
    environment["SOURCE_DATE_EPOCH"] = SOURCE_DATE_EPOCH
    subprocess.run(
        [
            sys.executable,
            "-m",
            "build",
            "--no-isolation",
            "--outdir",
            str(DIST),
        ],
        cwd=ROOT,
        env=environment,
        check=True,
    )
    subprocess.run([sys.executable, "scripts/demo.py", "--check"], cwd=ROOT, check=True)
    for artifact in sorted(DIST.iterdir()):
        if artifact.is_file():
            shutil.copy2(artifact, RELEASE / artifact.name)
    _example_bundle(RELEASE / f"lootlint-v{VERSION}-examples.zip")
    for suffix in ("html", "svg"):
        source = ROOT / "docs" / "assets" / f"demo-report.{suffix}"
        shutil.copy2(source, RELEASE / f"lootlint-v{VERSION}-demo-report.{suffix}")
    assets = sorted(path for path in RELEASE.iterdir() if path.is_file())
    checksum_lines = [f"{_sha256(path)}  {path.name}" for path in assets]
    (RELEASE / "SHA256SUMS.txt").write_text(
        "\n".join(checksum_lines) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print("Release assets:")
    for path in sorted(RELEASE.iterdir()):
        print(f"  {path.name}  {path.stat().st_size:,} bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

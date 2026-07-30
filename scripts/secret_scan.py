"""Small repository secret and release-hygiene scanner with no dependencies."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).parents[1]
SKIP_PARTS = {
    ".git",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    ".uv-cache",
    ".venv",
    "build",
    "dist",
    "htmlcov",
    "release",
    "reports",
    "site",
}
TEXT_SUFFIXES = {
    "",
    ".css",
    ".gd",
    ".html",
    ".json",
    ".md",
    ".ps1",
    ".py",
    ".toml",
    ".ts",
    ".txt",
    ".xml",
    ".yaml",
    ".yml",
}
PATTERNS = {
    "private key": re.compile(r"BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY"),
    "GitHub token": re.compile(r"gh[pousr]_[A-Za-z0-9]{30,}"),
    "AWS access key": re.compile(r"AKIA[0-9A-Z]{16}"),
    "Slack token": re.compile(r"xox[baprs]-[A-Za-z0-9-]{20,}"),
    "generic credential": re.compile(
        r"(?i)(?:api[_-]?key|secret|password)\s*[:=]\s*['\"][^'\"\s]{12,}['\"]"
    ),
}
FORBIDDEN_NAMES = {".env", "credentials.json", "id_rsa", "id_ed25519"}


def _tracked_files() -> list[Path]:
    result = subprocess.run(
        ["git", "ls-files", "-co", "--exclude-standard"],
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    if result.returncode == 0 and result.stdout.strip():
        return [ROOT / line for line in result.stdout.splitlines() if line.strip()]
    return [path for path in ROOT.rglob("*") if path.is_file()]


def main() -> int:
    findings: list[str] = []
    scanned = 0
    for path in sorted(_tracked_files()):
        relative = path.relative_to(ROOT)
        if any(part in SKIP_PARTS for part in relative.parts):
            continue
        if relative.as_posix() == "scripts/secret_scan.py":
            continue
        if path.name.lower() in FORBIDDEN_NAMES:
            findings.append(f"{relative}: forbidden credential filename")
            continue
        if path.suffix.lower() not in TEXT_SUFFIXES:
            continue
        try:
            if path.stat().st_size > 5 * 1024 * 1024:
                findings.append(f"{relative}: text file exceeds 5 MiB")
                continue
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        scanned += 1
        for label, pattern in PATTERNS.items():
            for match in pattern.finditer(text):
                line = text.count("\n", 0, match.start()) + 1
                findings.append(f"{relative}:{line}: possible {label}")
    if findings:
        print("Secret scan failed:")
        for finding in findings:
            print(f"  {finding}")
        return 1
    print(f"Secret scan passed: {scanned} text files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

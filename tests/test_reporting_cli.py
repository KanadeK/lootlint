"""Output formats and command-line integration."""

from __future__ import annotations

import json
import runpy
import sys
from dataclasses import replace
from pathlib import Path

from lootlint.analysis import simulate
from lootlint.audit import audit_spec
from lootlint.cli import main
from lootlint.models import Finding
from lootlint.parser import load_spec
from lootlint.reporting import (
    audit_console,
    findings_console,
    json_text,
    sarif_data,
    simulation_html,
    simulation_markdown,
)

from .conftest import EXAMPLES


def test_report_formats_are_self_contained_and_escaped(simple_spec) -> None:
    report = simulate(simple_spec, players=10, rolls_per_player=4)
    report = replace(report, source="<script>alert(1)</script>")
    finding = Finding("LLTEST", "warning", "watch <this>", "tables.root")

    html = simulation_html(report, findings=[finding])
    markdown = simulation_markdown(report, findings=[finding])
    sarif = sarif_data([finding], source="loot.toml")

    assert "<script>alert(1)</script>" not in html
    assert "&lt;script&gt;" in html
    assert "https://" not in html
    assert "LLTEST" in markdown
    assert sarif["version"] == "2.1.0"
    assert sarif["runs"][0]["results"][0]["ruleId"] == "LLTEST"


def test_console_and_json_rendering(simple_spec) -> None:
    audit = audit_spec(simple_spec, players=10, rolls_per_player=4)

    assert "LootLint audit: PASS" in audit_console(audit)
    assert findings_console([]) == "No findings."
    parsed = json.loads(json_text(audit))
    assert parsed["simulation"]["players"] == 10


def test_cli_validate_simulate_and_audit(tmp_path: Path, capsys) -> None:
    healthy = str(EXAMPLES / "roguelike" / "loot.toml")
    broken = str(EXAMPLES / "broken-pity" / "loot.toml")
    html_output = tmp_path / "report.html"

    assert main(["validate", healthy]) == 0
    assert (
        main(
            [
                "simulate",
                healthy,
                "--players",
                "20",
                "--rolls",
                "20",
                "--format",
                "html",
                "--output",
                str(html_output),
            ]
        )
        == 0
    )
    assert main(["audit", broken, "--players", "30", "--rolls", "60"]) == 1

    assert html_output.read_text(encoding="utf-8").startswith("<!doctype html>")
    assert "LL2005" in capsys.readouterr().out


def test_cli_init_schema_hunt_and_replay(tmp_path: Path) -> None:
    initialized = tmp_path / "new-loot.toml"
    schema = tmp_path / "schema.json"
    receipt = tmp_path / "receipt.json"
    broken = str(EXAMPLES / "broken-pity" / "loot.toml")

    assert main(["init", str(initialized), "--preset", "gacha"]) == 0
    assert main(["init", str(initialized), "--preset", "gacha"]) == 2
    assert main(["schema", "--output", str(schema)]) == 0
    assert (
        main(
            [
                "hunt",
                broken,
                "--target",
                "tag:legendary",
                "--min-misses",
                "50",
                "--seeds",
                "5",
                "--rolls",
                "60",
                "--output",
                str(receipt),
            ]
        )
        == 0
    )
    assert main(["replay", broken, str(receipt)]) == 0

    assert load_spec(initialized).root == "featured_banner"
    assert json.loads(schema.read_text(encoding="utf-8"))["title"].startswith("LootLint")


def test_cli_compare_and_parse_error(tmp_path: Path) -> None:
    baseline = str(EXAMPLES / "roguelike" / "loot.toml")
    candidate = str(EXAMPLES / "roguelike" / "loot-nerfed.toml")
    malformed = tmp_path / "bad.json"
    malformed.write_text("{", encoding="utf-8")

    assert (
        main(
            [
                "compare",
                baseline,
                candidate,
                "--players",
                "100",
                "--rolls",
                "80",
                "--max-p99-delta",
                "2",
            ]
        )
        == 1
    )
    assert main(["validate", str(malformed), "--format", "json"]) == 1


def test_invalid_audit_html_escapes_structural_messages(tmp_path: Path) -> None:
    malicious = tmp_path / "malicious.json"
    output = tmp_path / "invalid.html"
    malicious.write_text(
        json.dumps(
            {
                "version": 1,
                "root": "<script>alert(1)</script>",
                "items": {},
                "tables": {},
            }
        ),
        encoding="utf-8",
    )

    assert (
        main(
            [
                "audit",
                str(malicious),
                "--format",
                "html",
                "--output",
                str(output),
            ]
        )
        == 1
    )
    text = output.read_text(encoding="utf-8")
    assert "<script>alert(1)</script>" not in text
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in text


def test_cli_machine_readable_formats_and_safety_limits(
    tmp_path: Path,
    capsys,
) -> None:
    healthy = str(EXAMPLES / "roguelike" / "loot.toml")
    baseline = healthy
    candidate = str(EXAMPLES / "roguelike" / "loot-nerfed.toml")
    audit_json = tmp_path / "audit.json"
    audit_md = tmp_path / "audit.md"
    audit_sarif = tmp_path / "audit.sarif"
    simulation_json = tmp_path / "simulation.json"
    comparison_json = tmp_path / "comparison.json"

    assert main(["validate", healthy, "--format", "sarif"]) == 0
    assert (
        main(
            [
                "audit",
                healthy,
                "--players",
                "20",
                "--rolls",
                "20",
                "--format",
                "json",
                "--output",
                str(audit_json),
            ]
        )
        == 0
    )
    assert (
        main(
            [
                "audit",
                healthy,
                "--players",
                "20",
                "--rolls",
                "20",
                "--format",
                "markdown",
                "--output",
                str(audit_md),
            ]
        )
        == 0
    )
    assert (
        main(
            [
                "audit",
                healthy,
                "--players",
                "20",
                "--rolls",
                "20",
                "--format",
                "sarif",
                "--output",
                str(audit_sarif),
            ]
        )
        == 0
    )
    assert (
        main(
            [
                "simulate",
                healthy,
                "--players",
                "20",
                "--rolls",
                "20",
                "--format",
                "json",
                "--output",
                str(simulation_json),
            ]
        )
        == 0
    )
    assert (
        main(
            [
                "compare",
                baseline,
                candidate,
                "--players",
                "20",
                "--rolls",
                "20",
                "--format",
                "json",
                "--output",
                str(comparison_json),
            ]
        )
        == 0
    )
    assert main(["simulate", healthy, "--players", "50000001"]) == 2

    assert json.loads(audit_json.read_text(encoding="utf-8"))["passed"] is True
    assert audit_md.read_text(encoding="utf-8").startswith("# LootLint audit")
    assert json.loads(audit_sarif.read_text(encoding="utf-8"))["version"] == "2.1.0"
    assert json.loads(simulation_json.read_text(encoding="utf-8"))["players"] == 20
    assert json.loads(comparison_json.read_text(encoding="utf-8"))["players"] == 20
    assert "ERROR:" in capsys.readouterr().err


def test_cli_hunt_not_found_and_bad_receipt(tmp_path: Path) -> None:
    healthy = str(EXAMPLES / "roguelike" / "loot.toml")
    malformed_receipt = tmp_path / "receipt.json"
    malformed_receipt.write_text("{", encoding="utf-8")

    assert (
        main(
            [
                "hunt",
                healthy,
                "--target",
                "tag:legendary",
                "--min-misses",
                "100",
                "--seeds",
                "1",
                "--rolls",
                "2",
            ]
        )
        == 1
    )
    assert main(["hunt", healthy, "--target", "tag:missing", "--min-misses", "1"]) == 2
    assert main(["replay", healthy, str(malformed_receipt)]) == 1


def test_module_entrypoint_reports_version(monkeypatch) -> None:
    monkeypatch.setattr(sys, "argv", ["lootlint", "--version"])

    try:
        runpy.run_module("lootlint.__main__", run_name="__main__")
    except SystemExit as exc:
        assert exc.code == 0
    else:
        raise AssertionError("expected SystemExit")

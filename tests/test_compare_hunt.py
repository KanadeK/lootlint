"""Version regression and counterexample receipt workflows."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from lootlint.compare import compare_specs
from lootlint.hunt import (
    ReceiptError,
    hunt_counterexample,
    load_receipt,
    receipt_to_dict,
    replay_receipt,
)
from lootlint.parser import load_spec
from lootlint.reporting import json_text

from .conftest import EXAMPLES


def test_compare_detects_rate_and_p99_regression() -> None:
    baseline = load_spec(EXAMPLES / "roguelike" / "loot.toml")
    candidate = load_spec(EXAMPLES / "roguelike" / "loot-nerfed.toml")

    report = compare_specs(
        baseline,
        candidate,
        players=500,
        rolls_per_player=100,
        seed=7,
        max_rate_delta=0.01,
        max_p99_delta=5,
    )

    assert not report.passed
    assert {"LL3001", "LL3002"} <= {finding.code for finding in report.findings}
    assert report.item_drift[0].absolute_delta != 0


def test_compare_without_limits_is_evidence_only(simple_spec) -> None:
    report = compare_specs(simple_spec, simple_spec, players=20, rolls_per_player=5)

    assert report.passed
    assert all(drift.absolute_delta == 0 for drift in report.item_drift)
    assert report.target_drift[0].p99_delta == 0


def test_hunt_write_load_and_replay(tmp_path: Path) -> None:
    spec = load_spec(EXAMPLES / "broken-pity" / "loot.toml")
    receipt, found = hunt_counterexample(
        spec,
        target="tag:legendary",
        minimum_misses=60,
        seeds=10,
        rolls=80,
    )
    receipt_path = tmp_path / "receipt.json"
    receipt_path.write_text(json_text(receipt_to_dict(receipt)), encoding="utf-8")

    loaded = load_receipt(receipt_path)
    matched, message = replay_receipt(spec, loaded)

    assert found
    assert receipt.max_dry_streak >= 60
    assert matched
    assert "replay matched" in message


def test_replay_detects_fingerprint_and_outcome_changes(simple_spec) -> None:
    receipt, _ = hunt_counterexample(
        simple_spec,
        target="item:crown",
        minimum_misses=2,
        seeds=5,
        rolls=5,
    )

    matched, message = replay_receipt(
        replace(simple_spec, fingerprint="0" * 64),
        receipt,
    )
    assert not matched
    assert "fingerprint mismatch" in message

    changed = replace(
        receipt,
        outcomes=({"roll": 1, "drops": [], "events": []}, *receipt.outcomes[1:]),
    )
    matched, message = replay_receipt(simple_spec, changed)
    assert not matched
    assert "diverged" in message


def test_receipt_validation_and_replay_metadata_errors(
    simple_spec,
    tmp_path: Path,
) -> None:
    invalid = tmp_path / "invalid.json"
    invalid.write_text("[]", encoding="utf-8")
    missing = tmp_path / "missing.json"
    missing.write_text("{}", encoding="utf-8")

    try:
        load_receipt(invalid)
    except ReceiptError as exc:
        assert "root" in str(exc)
    else:
        raise AssertionError("expected ReceiptError")

    try:
        load_receipt(missing)
    except ReceiptError as exc:
        assert "field" in str(exc)
    else:
        raise AssertionError("expected ReceiptError")

    receipt, _ = hunt_counterexample(
        simple_spec,
        target="item:crown",
        minimum_misses=2,
        seeds=2,
        rolls=4,
    )
    matched, message = replay_receipt(
        simple_spec,
        replace(receipt, schema_version=2),
    )
    assert not matched
    assert "unsupported" in message

    matched, message = replay_receipt(
        simple_spec,
        replace(receipt, max_dry_streak=99),
    )
    assert not matched
    assert "dry-streak mismatch" in message

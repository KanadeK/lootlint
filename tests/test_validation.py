"""Structural rule coverage."""

from __future__ import annotations

from lootlint.validation import has_errors, validate_spec

from .conftest import raw_spec


def codes(spec) -> set[str]:
    return {finding.code for finding in validate_spec(spec)}


def test_valid_spec_has_no_findings(simple_spec) -> None:
    assert validate_spec(simple_spec) == ()
    assert has_errors([]) is False


def test_missing_root_items_and_tables_are_errors(spec_factory) -> None:
    value = raw_spec()
    value["root"] = "missing"
    value["items"] = {}
    value["tables"] = {}
    findings = validate_spec(spec_factory(value))

    assert {"LL1002", "LL1003", "LL1004"} <= {finding.code for finding in findings}
    assert has_errors(list(findings))


def test_entry_and_reference_rules(spec_factory) -> None:
    value = raw_spec()
    table = value["tables"]["chest"]
    table["draws"] = 3
    table["replacement"] = False
    table["entries"][0]["weight"] = 0
    table["entries"][0]["quantity"] = [3, 1]
    table["entries"][1]["id"] = "coin"
    table["entries"][1]["item"] = "missing"
    result = codes(spec_factory(value))

    assert {"LL1007", "LL1008", "LL1009", "LL1011", "LL1013"} <= result


def test_nested_cycle_and_missing_table_reference(spec_factory) -> None:
    value = raw_spec()
    value["tables"]["loop"] = {"entries": [{"id": "back", "table": "loop", "weight": 1}]}
    value["tables"]["chest"]["entries"][0] = {
        "id": "missing",
        "table": "not_there",
        "weight": 1,
    }
    result = codes(spec_factory(value))

    assert "LL1010" in result
    assert "LL1012" in result


def test_pity_rule_validation(spec_factory) -> None:
    value = raw_spec()
    value["pity"] = [
        {
            "id": "bad",
            "table": "missing",
            "entry": "nope",
            "starts_after": -1,
            "add_weight_per_miss": -1,
            "guarantee_at": 0,
        },
        {
            "id": "bad",
            "table": "chest",
            "entry": "nope",
            "starts_after": 4,
            "guarantee_at": 4,
        },
    ]
    result = codes(spec_factory(value))

    assert {"LL1014", "LL1015", "LL1016", "LL1017", "LL1018"} <= result


def test_expectation_validation(spec_factory) -> None:
    value = raw_spec()
    value["expectations"] = [
        {
            "id": "bad",
            "item": "coin",
            "tag": "common",
            "min_hit_rate": 1.2,
            "max_p99_first_hit": -1,
        },
        {
            "id": "bad",
            "tag": "missing",
            "min_hit_rate": 1.2,
            "max_hit_rate": 0.2,
            "max_dry_streak": -1,
        },
    ]
    result = codes(spec_factory(value))

    assert {"LL1019", "LL1020", "LL1021", "LL1022", "LL1023", "LL1024"} <= result


def test_unreachable_content_warns(spec_factory) -> None:
    value = raw_spec()
    value["items"]["orphan"] = {"tags": ["unused"]}
    value["tables"]["orphan"] = {"entries": [{"item": "orphan", "weight": 1}]}
    findings = validate_spec(spec_factory(value))

    assert {"LL1101", "LL1102"} <= {finding.code for finding in findings}
    assert not has_errors(list(findings))


def test_invalid_simulation_and_empty_table(spec_factory) -> None:
    value = raw_spec()
    value["simulation"]["players"] = 0
    value["tables"]["chest"]["entries"] = []
    result = codes(spec_factory(value))

    assert {"LL1006", "LL1025"} <= result

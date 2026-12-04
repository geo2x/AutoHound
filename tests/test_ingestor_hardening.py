# AutoHound © 2026 Gordon Prescott — MIT License

"""Robustness tests for the JSON ingestor against malformed and large exports.

Real BloodHound exports are messy: null where an array is expected, null
Properties, missing fields, mixed types in the data array, and the occasional
truncated or oversized file. The ingestor must survive all of these without
raising, skip what it cannot use, and still build a graph from the rest.
"""

import json
from pathlib import Path

import pytest

from autohound.ingestor.json_ingestor import JsonIngestor, _as_dict, _as_list
from autohound.models import NodeType


def _write(tmp_path: Path, name: str, obj) -> Path:
    p = tmp_path / name
    p.write_text(json.dumps(obj), encoding="utf-8")
    return p


def test_as_list_helper():
    assert _as_list([1, 2]) == [1, 2]
    assert _as_list(None) == []
    assert _as_list("not a list") == []
    assert _as_list({"a": 1}) == []


def test_as_dict_helper():
    assert _as_dict({"a": 1}) == {"a": 1}
    assert _as_dict(None) == {}
    assert _as_dict([1, 2]) == {}


def test_null_relationship_arrays(tmp_path):
    """Aces/Members/Sessions as null must not raise; node still ingests."""
    data = {"data": [{
        "ObjectIdentifier": "S-1-5-21-1-1-1-500",
        "Kind": "User",
        "Properties": {"name": "ADMIN@LAB.LOCAL", "admincount": True},
        "Aces": None,
        "Members": None,
        "LocalAdmins": None,
        "Sessions": None,
        "AllowedToDelegate": None,
    }]}
    graph = JsonIngestor(_write(tmp_path, "u.json", data)).ingest()
    assert graph.node_count() == 1


def test_null_properties(tmp_path):
    """Properties as null falls back to an empty dict, node still created."""
    data = {"data": [{
        "ObjectIdentifier": "S-1-5-21-1-1-1-1001",
        "Kind": "User",
        "Properties": None,
    }]}
    graph = JsonIngestor(_write(tmp_path, "u.json", data)).ingest()
    assert graph.node_count() == 1
    node = next(iter(graph.nodes.values()))
    assert node.name == "Unknown"


def test_non_dict_items_skipped(tmp_path):
    """Strings, nulls, and numbers in the data array are skipped, not fatal."""
    data = {"data": [
        None,
        "a bare string",
        42,
        {"ObjectIdentifier": "S-1-5-21-1-1-1-512", "Kind": "Group",
         "Properties": {"name": "DOMAIN ADMINS@LAB.LOCAL", "admincount": True}},
    ]}
    graph = JsonIngestor(_write(tmp_path, "mixed.json", data)).ingest()
    assert graph.node_count() == 1


def test_null_name_does_not_crash(tmp_path):
    """A null name must not crash high-value marking."""
    data = {"data": [{
        "ObjectIdentifier": "S-1-5-21-1-1-1-1002",
        "Kind": "Computer",
        "Properties": {"name": None},
    }]}
    graph = JsonIngestor(_write(tmp_path, "c.json", data)).ingest()
    assert graph.node_count() == 1


def test_malformed_json_counts_as_failure(tmp_path):
    """Truncated JSON is logged and counted, not raised."""
    p = tmp_path / "broken.json"
    p.write_text('{"data": [{"ObjectIdentifier": ', encoding="utf-8")
    ing = JsonIngestor(p)
    graph = ing.ingest()
    assert graph.node_count() == 0
    assert ing.files_failed == 1
    assert ing.files_processed == 0


def test_top_level_scalar_ignored(tmp_path):
    """A JSON file that is just a number or string ingests nothing, no crash."""
    ing = JsonIngestor(_write(tmp_path, "scalar.json", 123))
    graph = ing.ingest()
    assert graph.node_count() == 0
    assert ing.files_processed == 1


def test_oversized_file_skipped(tmp_path, monkeypatch):
    """A file over the byte limit is skipped and counted as failed."""
    import autohound.ingestor.json_ingestor as mod
    monkeypatch.setattr(mod, "MAX_INGEST_FILE_BYTES", 10)
    data = {"data": [{"ObjectIdentifier": "S-1-5-21-1-1-1-500", "Kind": "User",
                      "Properties": {"name": "X@LAB.LOCAL"}}]}
    ing = JsonIngestor(_write(tmp_path, "big.json", data))
    graph = ing.ingest()
    assert graph.node_count() == 0
    assert ing.files_failed == 1


def test_directory_with_one_bad_file(tmp_path):
    """One broken file in a directory must not lose the good one."""
    good = {"data": [{"ObjectIdentifier": "S-1-5-21-1-1-1-512", "Kind": "Group",
                      "Properties": {"name": "DOMAIN ADMINS@LAB.LOCAL", "admincount": True}}]}
    _write(tmp_path, "good.json", good)
    (tmp_path / "bad.json").write_text("{not json", encoding="utf-8")
    ing = JsonIngestor(tmp_path)
    graph = ing.ingest()
    assert graph.node_count() == 1
    assert ing.files_processed == 1
    assert ing.files_failed == 1


def test_data_key_null(tmp_path):
    """A null 'data' value is treated as an empty array."""
    graph = JsonIngestor(_write(tmp_path, "nd.json", {"data": None})).ingest()
    assert graph.node_count() == 0


def test_legacy_format_parsing(tmp_path):
    """Legacy flat objects with type and relationship arrays still parse."""
    data = [{
        "objectid": "S-1-5-21-1-1-1-1003",
        "type": "user",
        "name": "LEGACY@LAB.LOCAL",
        "admincount": False,
        "MemberOf": ["S-1-5-21-1-1-1-512"],
    }]
    graph = JsonIngestor(_write(tmp_path, "legacy.json", data)).ingest()
    assert graph.node_count() >= 1
    users = [n for n in graph.nodes.values() if n.node_type == NodeType.USER]
    assert len(users) == 1
    assert graph.edge_count() == 1


def test_legacy_null_type(tmp_path):
    """Legacy object with null type maps to UNKNOWN, no crash."""
    data = [{"objectid": "S-1-5-21-1-1-1-1004", "type": None, "name": "X"}]
    graph = JsonIngestor(_write(tmp_path, "lt.json", data)).ingest()
    assert graph.node_count() == 1
    assert next(iter(graph.nodes.values())).node_type == NodeType.UNKNOWN


def test_ace_null_entries_skipped(tmp_path):
    """Null entries inside an Aces array are skipped."""
    data = {"data": [{
        "ObjectIdentifier": "S-1-5-21-1-1-1-1005",
        "Kind": "User",
        "Properties": {"name": "T@LAB.LOCAL"},
        "Aces": [None, {"PrincipalSID": "S-1-5-21-1-1-1-512", "RightName": "GenericAll"}],
    }]}
    graph = JsonIngestor(_write(tmp_path, "ace.json", data)).ingest()
    assert graph.edge_count() == 1

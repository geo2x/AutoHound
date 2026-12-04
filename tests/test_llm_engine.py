# AutoHound © 2026 Gordon Prescott

"""Tests for the LLM engine (backend-agnostic)."""

import json

import pytest

from autohound.models import AttackPath, AttackStep, EdgeType
from autohound.reasoning.backends import LLMBackend
from autohound.reasoning.llm_engine import LLMEngine


class FakeBackend(LLMBackend):
    """A scripted backend that returns queued responses (or raises)."""

    def __init__(self, responses=None):
        self.name = "fake"
        self.model = "fake-model-1"
        self._responses = list(responses or [])
        self.calls = []

    def queue(self, text):
        self._responses.append(text)
        return self

    def complete(self, system, user, effort="medium"):
        self.calls.append({"system": system, "user": user, "effort": effort})
        if not self._responses:
            raise AssertionError("FakeBackend had no queued response")
        nxt = self._responses.pop(0)
        if isinstance(nxt, Exception):
            raise nxt
        return nxt


@pytest.fixture
def engine():
    return LLMEngine(backend=FakeBackend())


class TestLLMEngine:
    def test_engine_exposes_backend_model(self):
        eng = LLMEngine(backend=FakeBackend())
        assert eng.model == "fake-model-1"
        assert eng.backend.name == "fake"

    def test_extract_json_raw(self, engine):
        result = engine._extract_json('{"path_id": "test", "name": "Test Path"}')
        assert result is not None
        assert result["path_id"] == "test"

    def test_extract_json_code_block(self, engine):
        text = 'Here is the result:\n```json\n{"path_id": "test", "name": "T"}\n```\n'
        result = engine._extract_json(text)
        assert result is not None
        assert result["path_id"] == "test"

    def test_extract_json_embedded(self, engine):
        text = 'The analysis shows: {"path_id": "test", "name": "T"} as the result.'
        result = engine._extract_json(text)
        assert result is not None
        assert result["path_id"] == "test"

    def test_extract_json_garbage(self, engine):
        assert engine._extract_json("This is just plain text with no JSON at all.") is None

    def test_parse_edge_type_valid(self, engine):
        assert engine._parse_edge_type("MemberOf") == EdgeType.MEMBER_OF
        assert engine._parse_edge_type("GenericAll") == EdgeType.GENERIC_ALL

    def test_parse_edge_type_invalid(self, engine):
        assert engine._parse_edge_type("InvalidType") == EdgeType.UNKNOWN

    def test_discover_paths_with_response(self):
        payload = json.dumps([{
            "path_id": "path1",
            "name": "Test Attack Path",
            "description": "A test path",
            "start_node": "User1",
            "end_node": "Domain Admins",
            "impact_score": 90,
            "stealth_score": 70,
            "complexity_score": 50,
            "steps": [{
                "sequence": 1,
                "source_node": "User1",
                "target_node": "Domain Admins",
                "technique": "Add to group",
                "edge_type": "AddMember",
            }],
        }])
        eng = LLMEngine(backend=FakeBackend([payload]))
        paths = eng.discover_paths("Test graph description")
        assert len(paths) == 1
        assert paths[0].path_id == "path1"
        assert len(paths[0].steps) == 1

    def test_discover_paths_passes_effort(self):
        backend = FakeBackend(["[]"])
        eng = LLMEngine(backend=backend)
        eng.discover_paths("graph")
        assert backend.calls[0]["effort"] == "high"  # DISCOVERY_EFFORT

    def test_event_ids_coerced_to_strings(self):
        """Regression: models return Event IDs as ints; must be normalized to str
        so report generation (which joins them) never crashes."""
        payload = json.dumps([{
            "path_id": "p", "name": "n", "description": "d",
            "steps": [{
                "sequence": 1, "source_node": "a", "target_node": "b",
                "technique": "t", "edge_type": "MemberOf",
                "event_ids": [4769, 4624],  # ints, as a model would emit
            }],
        }])
        eng = LLMEngine(backend=FakeBackend([payload]))
        paths = eng.discover_paths("graph")
        assert paths[0].steps[0].event_ids == ["4769", "4624"]
        assert all(isinstance(e, str) for e in paths[0].steps[0].event_ids)

    def test_discover_paths_malformed_json(self):
        eng = LLMEngine(backend=FakeBackend(["This is not JSON at all"]))
        with pytest.raises(ValueError, match="LLM response did not contain valid JSON"):
            eng.discover_paths("Test graph description")

    def test_enrich_path(self):
        path = AttackPath(
            path_id="test1", name="Test Path", description="Test",
            steps=[AttackStep(
                sequence=1, source_node="User1", target_node="Admin",
                technique="Test", edge_type=EdgeType.MEMBER_OF,
            )],
        )
        enriched_data = json.dumps({
            "path_id": "test1", "name": "Test Path", "description": "Test",
            "steps": [{
                "sequence": 1, "source_node": "User1", "target_node": "Admin",
                "technique": "Test", "edge_type": "MemberOf",
                "commands": ["net group 'Domain Admins' User1 /add"],
                "attack_technique_id": "T1098",
                "attack_technique_name": "Account Manipulation",
            }],
        })
        eng = LLMEngine(backend=FakeBackend([enriched_data]))
        enriched = eng.enrich_path(path, "Graph context")
        assert enriched.steps[0].commands == ["net group 'Domain Admins' User1 /add"]
        assert enriched.steps[0].attack_technique_id == "T1098"

    def test_enrich_path_returns_original_on_backend_error(self):
        path = AttackPath(path_id="p", name="P", description="d")
        eng = LLMEngine(backend=FakeBackend([RuntimeError("boom")]))
        # enrich_path swallows errors and returns the original path
        result = eng.enrich_path(path, "ctx")
        assert result is path

    def test_truncate_context(self, engine):
        truncated = engine._truncate_context("Line 1\nLine 2\nLine 3\nLine 4", 15)
        assert truncated == "Line 1\nLine 2"
        assert len(truncated) < 15

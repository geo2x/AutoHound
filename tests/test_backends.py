# AutoHound © 2026 Gordon Prescott

"""Tests for pluggable LLM backends."""

from unittest.mock import Mock, patch

import pytest

from autohound.reasoning.backends import (
    AnthropicBackend,
    OpenAICompatibleBackend,
    RefusalError,
    build_backend,
)


# --------------------------------------------------------------------------- #
# AnthropicBackend
# --------------------------------------------------------------------------- #
class TestAnthropicBackend:
    @pytest.fixture
    def mock_anthropic(self):
        with patch("autohound.reasoning.backends.Anthropic") as mock:
            client = Mock()
            mock.return_value = client
            models_data = Mock()
            models_data.data = [
                Mock(id="claude-haiku-5-5"),
                Mock(id="claude-opus-5-5"),
                Mock(id="claude-sonnet-5-5"),
                Mock(id="claude-opus-4-8"),
            ]
            client.models.list.return_value = models_data
            yield client

    def test_requires_api_key(self, monkeypatch):
        monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
        with pytest.raises(ValueError, match="API key required"):
            AnthropicBackend()

    def test_auto_detects_best_model(self, mock_anthropic):
        backend = AnthropicBackend(api_key="k")
        # opus-5-5 beats sonnet-5-5, haiku-5-5 and opus-4-8
        assert backend.model == "claude-opus-5-5"

    def test_explicit_model_wins(self, mock_anthropic):
        backend = AnthropicBackend(api_key="k", model="claude-sonnet-5-5")
        assert backend.model == "claude-sonnet-5-5"

    def test_detection_falls_back_on_error(self, mock_anthropic):
        mock_anthropic.models.list.side_effect = RuntimeError("network down")
        backend = AnthropicBackend(api_key="k")
        assert backend.model == "claude-opus-5-5"  # DEFAULT_MODEL

    @pytest.mark.parametrize("a,b", [
        ("claude-opus-5-5", "claude-sonnet-5-5"),
        ("claude-opus-5-5", "claude-opus-4-8"),
        ("claude-opus-5", "claude-opus-4-7"),
        ("claude-sonnet-5-5", "claude-haiku-5-5"),
        ("claude-opus-6", "claude-opus-5-5"),  # future-proof
    ])
    def test_score_ordering(self, a, b):
        assert AnthropicBackend._score_model(a) > AnthropicBackend._score_model(b)

    def test_response_text_skips_thinking_blocks(self):
        resp = Mock()
        thinking = Mock(spec=["type"])
        thinking.type = "thinking"
        text_block = Mock()
        text_block.type = "text"
        text_block.text = "hello world"
        resp.content = [thinking, text_block]
        assert AnthropicBackend._response_text(resp) == "hello world"

    def test_complete_raises_on_refusal(self, mock_anthropic):
        backend = AnthropicBackend(api_key="k")
        resp = Mock()
        resp.stop_reason = "refusal"
        resp.stop_details = Mock(category="cyber")
        mock_anthropic.messages.create.return_value = resp
        with pytest.raises(RefusalError, match="cyber"):
            backend.complete("sys", "user")

    def test_complete_returns_text(self, mock_anthropic):
        backend = AnthropicBackend(api_key="k")
        resp = Mock()
        resp.stop_reason = "end_turn"
        block = Mock()
        block.type = "text"
        block.text = "the answer"
        resp.content = [block]
        mock_anthropic.messages.create.return_value = resp
        assert backend.complete("sys", "user") == "the answer"


# --------------------------------------------------------------------------- #
# OpenAICompatibleBackend
# --------------------------------------------------------------------------- #
class TestOpenAICompatibleBackend:
    def _make(self, model="m1", **kw):
        # model given -> skips auto-detection (no HTTP during construction)
        return OpenAICompatibleBackend(base_url="http://x/v1", model=model, **kw)

    def test_pick_newest_by_created(self):
        models = [
            {"id": "old", "created": 100},
            {"id": "new", "created": 300},
            {"id": "mid", "created": 200},
        ]
        assert OpenAICompatibleBackend._pick_newest(models) == "new"

    def test_pick_newest_by_version(self):
        models = [{"id": "grok-3"}, {"id": "grok-4-7"}, {"id": "grok-4"}]
        assert OpenAICompatibleBackend._pick_newest(models) == "grok-4-7"

    def test_headers_include_auth_when_key_present(self):
        b = self._make(api_key="secret")
        assert b._headers()["Authorization"] == "Bearer secret"

    def test_headers_omit_auth_when_no_key(self):
        b = self._make(api_key="")
        assert "Authorization" not in b._headers()

    def test_detect_model_lists_and_picks_newest(self):
        with patch.object(
            OpenAICompatibleBackend, "_list_models",
            return_value=[{"id": "a", "created": 1}, {"id": "b", "created": 2}],
        ):
            b = OpenAICompatibleBackend(base_url="http://x/v1", name="grok")
            assert b.model == "b"

    def test_detect_model_falls_back_to_default(self):
        with patch.object(OpenAICompatibleBackend, "_list_models", side_effect=RuntimeError):
            b = OpenAICompatibleBackend(
                base_url="http://x/v1", name="kimi", default_model="kimi-latest"
            )
            assert b.model == "kimi-latest"

    def test_detect_model_errors_without_default(self):
        with patch.object(OpenAICompatibleBackend, "_list_models", side_effect=RuntimeError):
            with pytest.raises(ValueError, match="Pass an explicit --model"):
                OpenAICompatibleBackend(base_url="http://x/v1", name="ollama")

    def test_complete_posts_and_parses(self):
        b = self._make(api_key="k")
        with patch(
            "autohound.reasoning.backends._http_json",
            return_value={"choices": [{"message": {"content": "path analysis here"}}]},
        ) as http:
            out = b.complete("sys", "user", effort="high")
        assert out == "path analysis here"
        # correct endpoint + payload shape
        args, kwargs = http.call_args
        assert args[0] == "http://x/v1/chat/completions"
        assert kwargs["payload"]["model"] == "m1"
        assert kwargs["payload"]["messages"][0]["role"] == "system"

    def test_complete_raises_on_bad_shape(self):
        b = self._make()
        with patch("autohound.reasoning.backends._http_json", return_value={"unexpected": True}):
            with pytest.raises(ValueError, match="Unexpected response shape"):
                b.complete("sys", "user")


# --------------------------------------------------------------------------- #
# build_backend factory
# --------------------------------------------------------------------------- #
class TestBuildBackend:
    def test_claude(self, monkeypatch):
        with patch("autohound.reasoning.backends.Anthropic"):
            b = build_backend("claude", api_key="k", model="claude-opus-5-5")
        assert b.name == "claude"
        assert b.model == "claude-opus-5-5"

    def test_unknown_backend_errors(self):
        with pytest.raises(ValueError, match="Unknown backend"):
            build_backend("gpt-9000")

    def test_grok_uses_preset_base_url_and_env_key(self, monkeypatch):
        monkeypatch.setenv("XAI_API_KEY", "xai-123")
        with patch.object(OpenAICompatibleBackend, "_list_models", side_effect=RuntimeError):
            b = build_backend("grok")
        assert b.name == "grok"
        assert b.base_url == "https://api.x.ai/v1"
        assert b.api_key == "xai-123"
        assert b.model == "grok-4"  # preset default when listing unavailable

    def test_kimi_default_model(self, monkeypatch):
        monkeypatch.setenv("MOONSHOT_API_KEY", "ms-123")
        with patch.object(OpenAICompatibleBackend, "_list_models", side_effect=RuntimeError):
            b = build_backend("kimi")
        assert b.base_url == "https://api.moonshot.ai/v1"
        assert b.model == "kimi-latest"

    def test_base_url_override(self):
        with patch.object(OpenAICompatibleBackend, "_list_models",
                          return_value=[{"id": "local-model"}]):
            b = build_backend("local", base_url="http://127.0.0.1:1234/v1")
        assert b.base_url == "http://127.0.0.1:1234/v1"
        assert b.model == "local-model"

    def test_ollama_explicit_model_no_http(self):
        b = build_backend("ollama", model="llama3.1")
        assert b.name == "ollama"
        assert b.base_url == "http://localhost:11434/v1"
        assert b.model == "llama3.1"

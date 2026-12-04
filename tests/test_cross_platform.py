# AutoHound © 2026 Gordon Prescott — MIT License

"""Cross-platform output tests.

AutoHound must run on Windows as well as Linux. The historical failure is the
banner and AD object names: they contain non-ASCII characters, and a stock
Windows console uses a legacy code page, so printing them raised
UnicodeEncodeError and aborted the tool at startup. These tests lock in the
UTF-8 output guard.
"""

import io

from autohound.cli import BANNER, _ensure_utf8_output


def test_banner_contains_non_ascii():
    """The banner really does have the characters that break legacy consoles."""
    assert any(ord(ch) > 127 for ch in BANNER)


def test_banner_encodes_as_utf8():
    """Once UTF-8 is in effect, the banner encodes cleanly."""
    BANNER.encode("utf-8")  # must not raise


def test_ensure_utf8_output_is_safe_to_call():
    """Calling the guard must never raise, even repeatedly."""
    _ensure_utf8_output()
    _ensure_utf8_output()


def test_reconfigure_called_on_streams(monkeypatch):
    """The guard reconfigures stdout/stderr to UTF-8 with replacement."""
    calls = []

    class FakeStream:
        def reconfigure(self, encoding=None, errors=None):
            calls.append((encoding, errors))

    monkeypatch.setattr("autohound.cli.sys.stdout", FakeStream())
    monkeypatch.setattr("autohound.cli.sys.stderr", FakeStream())
    _ensure_utf8_output()
    assert ("utf-8", "replace") in calls
    assert len(calls) == 2


def test_guard_tolerates_streams_without_reconfigure(monkeypatch):
    """A stream wrapper lacking reconfigure (e.g. a plain buffer) is skipped."""
    monkeypatch.setattr("autohound.cli.sys.stdout", io.StringIO())
    monkeypatch.setattr("autohound.cli.sys.stderr", io.StringIO())
    _ensure_utf8_output()  # must not raise


def test_legacy_codepage_stream_does_not_abort(monkeypatch):
    """Simulate a cp1252 console: after the guard, banner output does not crash."""
    # A TextIOWrapper over bytes with cp1252 would raise on the box chars.
    raw = io.BytesIO()
    cp1252 = io.TextIOWrapper(raw, encoding="cp1252")
    monkeypatch.setattr("autohound.cli.sys.stdout", cp1252)
    # The guard flips it to utf-8 with replacement, so this write is safe.
    _ensure_utf8_output()
    print(BANNER)  # exercises the reconfigured stream
    cp1252.flush()
    assert raw.getvalue()  # something was written, no exception

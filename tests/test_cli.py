# AutoHound © 2026 Gordon Prescott — MIT License

"""Tests for CLI interface."""

from click.testing import CliRunner

from autohound import __version__
from autohound.cli import main


def test_cli_help():
    """Test CLI help output."""
    runner = CliRunner()
    result = runner.invoke(main, ['--help'])

    assert result.exit_code == 0
    assert 'AutoHound' in result.output
    assert '--input' in result.output
    assert '--output' in result.output


def test_cli_version():
    """Test version flag reports the installed package version."""
    runner = CliRunner()
    result = runner.invoke(main, ['--version'])

    assert result.exit_code == 0
    assert __version__ in result.output


def test_cli_lists_backends_in_help():
    """The multi-backend option is advertised in help."""
    runner = CliRunner()
    result = runner.invoke(main, ['--help'])
    assert '--backend' in result.output
    for backend in ('claude', 'ollama', 'grok', 'kimi'):
        assert backend in result.output


def test_cli_missing_input():
    """Test that CLI fails without input."""
    runner = CliRunner()
    result = runner.invoke(main, ['--skip-auth-check'])
    
    # Should fail because --input is required
    assert result.exit_code != 0

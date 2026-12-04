<p align="center">
  <img src="assets/autohound_small.png" width="150" alt="AutoHound">
</p>

<h1 align="center">AutoHound</h1>
<p align="center">
  <b>AI-Powered Active Directory Attack Path Analysis</b><br>
  <i>by ACH Research Division</i>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/python-3.11+-6a0dad?style=for-the-badge&labelColor=0a0a0a" alt="Python 3.11+">
  <img src="https://img.shields.io/badge/platform-linux%20%7C%20windows-6a0dad?style=for-the-badge&labelColor=0a0a0a" alt="Platform">
  <img src="https://img.shields.io/badge/license-MIT-c77dff?style=for-the-badge&labelColor=0a0a0a" alt="MIT License">
</p>

---

## What it does

AutoHound reads an Active Directory graph from a BloodHound JSON export or a live
Neo4j database. It finds privilege-escalation paths toward high-value targets like
Domain Admin, scores them, maps the techniques to MITRE ATT&CK, and writes a
Markdown report plus an ATT&CK Navigator layer you can load in the browser.

BloodHound gives you the graph. AutoHound walks it for you and tells you where the
paths to Domain Admin are.

## Pick your own model

The model is a command-line flag, not a hard dependency. Point AutoHound at:

- `claude`: Anthropic (default)
- `ollama` or `local`: a local model via Ollama or any OpenAI-compatible server (LM Studio, vLLM, llama.cpp)
- `grok`: xAI
- `kimi`: Moonshot
- `openai`: OpenAI or any `/v1` endpoint

Each backend asks the provider which models it has and uses the newest one. Pin a
specific model with `--model`.

## Features

- Ingests BloodHound CE JSON (a file or a folder of files) or a live Neo4j/BloodHound database.
- Parses the graph, flags Tier 0 / high-value targets, and serializes it for the model.
- Runs a discovery pass for paths and an enrichment pass that adds commands, ATT&CK IDs, Event IDs, Sigma references, and remediation.
- Writes `autohound_report.md` and `attack_navigator_layer.json`.
- Runs on Linux and Windows. Pure Python, no compiled parts.

## Install

You need Python 3.11 or newer.

```bash
git clone https://github.com/geo2x/AutoHound.git
cd AutoHound
pip install -e .          # or: pip install -r requirements.txt
```

Copy `.env.example` to `.env` and set the key for whichever backend you use. A
local Ollama model needs no key.

## Usage

```bash
# BloodHound JSON export, Claude backend
autohound --input ./bloodhound_export.json --output ./reports

# Local model through Ollama, no hosted API in the loop
autohound --input ./bloodhound_export.json --backend ollama --model llama3.1

# Grok or Kimi (set XAI_API_KEY / MOONSHOT_API_KEY, or pass --api-key)
autohound --input ./export.json --backend grok
autohound --input ./export.json --backend kimi

# Any OpenAI-compatible endpoint
autohound --input ./export.json --backend openai --base-url http://127.0.0.1:1234/v1 --model my-model

# Live Neo4j / BloodHound database
autohound --neo4j-uri bolt://localhost:7687 --neo4j-password <pw> --output ./reports
```

`autohound --help` lists every option.

### Backends and refusals

Hosted models enforce their own content policies. Claude's safety classifier
often declines to write weaponized exploitation commands, even for an authorized
engagement. AutoHound reports that and points you at another backend. For
offensive generation in a lab you control, run a local model with
`--backend ollama`. That is a property of the model you chose, not of the tool.

## Output

| File | Contents |
|------|----------|
| `autohound_report.md` | Paths, techniques, commands, ATT&CK mapping, detection and remediation |
| `attack_navigator_layer.json` | Load at <https://mitre-attack.github.io/attack-navigator/> |

## Development

```bash
pip install -e '.[dev]'
pytest                 # 107 tests
ruff check autohound
```

`installer/` holds a Windows Electron installer for packaging a GUI build. The CLI
is the supported path on every platform.

## Legal

Use AutoHound only on systems you own or have written permission to test.
Unauthorized use can violate the Computer Fraud and Abuse Act and similar laws.
The authors take no responsibility for misuse.

## License

MIT. See [LICENSE](LICENSE).

<p align="center">
  © 2026 Gordon Prescott, ACH Research Division
</p>

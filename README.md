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

## What is AutoHound?

AutoHound reads an Active Directory graph (a **BloodHound** JSON export or a live
**Neo4j** database), reasons over it with an LLM to surface privilege-escalation
paths toward high-value targets like Domain Admin, scores each path, maps the
techniques to **MITRE ATT&CK**, and writes a full Markdown report plus an ATT&CK
Navigator layer.

> BloodHound shows you the map. AutoHound tells you the route.

**Bring your own model.** AutoHound is backend-agnostic — point it at Claude, a
local model via **Ollama** or any OpenAI-compatible server (LM Studio, vLLM,
llama.cpp), **xAI Grok**, **Moonshot Kimi**, or **OpenAI**. Offensive tooling
shouldn't depend on a single hosted model that can refuse mid-engagement, so the
model is a flag, not a hard dependency.

---

## Features

- **Two ingest paths** — BloodHound CE JSON exports (file or directory) or a live Neo4j/BloodHound database.
- **Deterministic graph core** — parses nodes/edges, identifies high-value targets, and serializes the graph for analysis without needing an LLM to find structure.
- **LLM attack-path reasoning** — discovery + enrichment passes produce multi-hop paths with techniques, commands, ATT&CK IDs, detection notes (Event IDs / Sigma), and remediation.
- **Pluggable backends** — `claude`, `ollama`, `local`, `grok`, `kimi`, `openai`; each auto-detects the newest model the provider offers, or pin one with `--model`.
- **Reports** — `autohound_report.md` (full write-up) and `attack_navigator_layer.json` (import at the MITRE ATT&CK Navigator).
- **Cross-platform** — pure-Python CLI; runs on Linux and Windows.

---

## Install

Requires **Python 3.11+**.

```bash
git clone https://github.com/geo2x/AutoHound.git
cd AutoHound
pip install -e .          # or: pip install -r requirements.txt
```

Copy `.env.example` to `.env` and set the API key for the backend you plan to use
(none needed for a local Ollama model).

---

## Quick Start

```bash
# Analyze a BloodHound JSON export with Claude (default backend)
autohound --input ./bloodhound_export.json --output ./reports

# Use a LOCAL model via Ollama (no hosted API, no refusals)
autohound --input ./bloodhound_export.json --backend ollama --model llama3.1

# Grok or Kimi (set XAI_API_KEY / MOONSHOT_API_KEY, or pass --api-key)
autohound --input ./export.json --backend grok
autohound --input ./export.json --backend kimi

# Any OpenAI-compatible endpoint (self-hosted / proxy)
autohound --input ./export.json --backend openai --base-url http://127.0.0.1:1234/v1 --model my-model

# Analyze a live Neo4j / BloodHound database
autohound --neo4j-uri bolt://localhost:7687 --neo4j-password <pw> --output ./reports
```

Run `autohound --help` for all options.

### A note on backends and refusals

Hosted models apply their own content policies. Claude's safety classifier will
often **refuse** to generate weaponized exploitation commands, even in an
authorized engagement — AutoHound reports this clearly and suggests switching
backends. For reliable offensive generation in an authorized lab, run a **local
model** (`--backend ollama`) or another provider. This is a property of the model
you choose, not of AutoHound.

---

## Output

| File | Description |
|------|-------------|
| `autohound_report.md` | Full attack-path report: paths, techniques, commands, ATT&CK mapping, detection & remediation |
| `attack_navigator_layer.json` | MITRE ATT&CK Navigator layer — import at <https://mitre-attack.github.io/attack-navigator/> |

---

## Development

```bash
pip install -e '.[dev]'
pytest                 # 107 tests
ruff check autohound   # lint
```

A Windows Electron installer lives in `installer/` for packaging a GUI build; the
CLI above is the supported cross-platform path.

---

## Legal

**For authorized penetration testing and red-team engagements only.** Use only on
systems you own or have explicit written permission to test. Unauthorized use may
violate the Computer Fraud and Abuse Act (CFAA) and equivalent laws. The authors
accept no liability for misuse.

---

## License

MIT — see [LICENSE](LICENSE).

<p align="center">
  © 2026 Gordon Prescott — ACH Research Division
</p>

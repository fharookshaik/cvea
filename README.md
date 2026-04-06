# CVEA — AI-Powered Vulnerability Scanner

Agentic vulnerability scanner that detects vulnerabilities in your project, generates AI-powered migration plans, and validates fixes in isolated Docker sandboxes.

## Features

- **Multi-Ecosystem Scanning** — Python (PyPI), npm, Go, Rust
- **Vulnerability Detection** — Queries OSV.dev for known vulnerabilities
- **AI-Powered Fix Planning** — Uses LLMs to generate detailed migration instructions with breaking changes analysis
- **Sandbox Testing** — Validates dependency upgrades in isolated Docker containers
- **Multiple Output Formats** — Terminal, JSON, Markdown, SARIF
- **Streaming LLM Output** — Watch the AI think and respond in real-time

## Requirements

- Python 3.12+
- Docker (optional, for sandbox testing)
- API key for LLM (OpenRouter, OpenAI, or Ollama)

## Installation

```bash
# Clone the repository
git clone https://github.com/your-org/cvea.git
cd cvea

# Install dependencies
uv sync

# With Docker testing support
uv sync --all-extras
```

## Quick Start

```bash
# Scan a repository
cvea main /path/to/project

# Scan with sandbox testing (requires Docker)
cvea main /path/to/project --test

# Output as JSON
cvea main /path/to/project -f json

# Output to specific directory
cvea main /path/to/project -f all -o ./reports
```

## Configuration

CVEA uses two configuration sources:

### 1. Environment Variables (`.env`)

Create a `.env` file in the project root with your API keys:

```bash
# Required for LLM-powered fixes
OPENROUTER_API_KEY=sk-or-v1-xxxx

# Or use OpenAI instead
# OPENAI_API_KEY=sk-xxxx

# Or use Ollama (local)
# OLLAMA_BASE_URL=http://localhost:11434

# Optional: NVD API key for higher rate limits
# NVD_API_KEY=xxxx
```

Copy `.env.example` as a template:

```bash
cp .env.example .env
# Edit .env with your API keys
```

### 2. YAML Config (`.cvea.yaml`)

Create a `.cvea.yaml` file for non-sensitive settings:

```yaml
testing:
  enabled: true
  docker:
    timeout: 300
    memory_limit: 2g
    cpu_limit: 2
    network: true
    cleanup: true

llm:
  provider: openrouter
  model: minimax/minimax-m2.5:free
  # api_key loaded from .env
```

## CLI Options

```
cvea main REPO_PATH [OPTIONS]

Arguments:
  REPO_PATH              Path to the repository to scan

Options:
  -f, --format FORMAT    Output format: terminal, json, markdown, sarif, all
                        (default: terminal)
  -o, --output DIR      Output directory for reports (default: .)
  -t, --test            Enable sandbox testing with Docker
  --nvd-key KEY         NVD API key (or set NVD_API_KEY env var)
  -v, --verbose         Enable verbose logging
  --version             Show version number
  -h, --help            Show help message
```

## Example Output

```
╭────────────────────── Starting Scan ──────────────────────╮
│ CVEA Security Scanner                                     │
│                                                           │
│ Repository: /Users/fharook/Documents/Projects/myapp       │
│ Testing: Enabled                                          │
│ Steps: 6                                                  │
╰───────────────────────────────────────────────────────────╯

Scanner: Detected pypi project
Scanner: Found 12 dependencies

Vulnerability Lookup: Querying OSV.dev...
Vulnerability Lookup: Found 3 vulnerabilities
  requests@2.31.0:
    MODERATE GHSA-xxxx -> 2.32.0
      Session does not verify requests...

Fix Agent: Analyzing vulnerabilities...
  Using LLM to analyze fix options and breaking changes...

LLM Call #1 model=openrouter/minimax/minimax-m2.5:free (sync)
╭────────────────────────────── Thinking Process ─────────────────────────────╮
│ Analyzing vulnerability fixes for the requests package...                   │
│                                                                             │
│ Key findings:                                                               │
│ 1. The vulnerability is related to certificate verification                 │
│ 2. Version 2.32.0 includes the security fix                                 │
│ 3. No breaking changes expected between 2.31.0 and 2.32.0                   │
╰──────────────────────────── 5.2s • 892 chars ───────────────────────────────╯

Fix Agent: Generated 1 migration plan(s)
  requests 2.31.0 -> 2.32.0
    Steps: 2

Sandbox: Building Docker environments...
Sandbox: Completed 1 test(s)
  requests:2.31.0->2.32.0: PASS
    Baseline: 1 passed, 0 failed
    After fix: 1 passed, 0 failed

Export: Exported 1 sandbox project(s)
Report: Finalizing scan report...

╭────────────── Scan Complete ───────────────╮
│ CVEA Security Scan Report                  │
│ Vulnerabilities: 3 (1 HIGH, 2 MODERATE)    │
│ Fixes Applied: 1                           │
│ Test Status: PASS                          │
╰────────────────────────────────────────────╯
```

## Supported Ecosystems

| Ecosystem | Manifest Files                                   |
| --------- | ------------------------------------------------ |
| Python    | `requirements.txt`, `pyproject.toml`, `setup.py` |
| npm       | `package.json`                                   |
| Go        | `go.mod`                                         |
| Rust      | `Cargo.toml`                                     |

## Report Formats

| Format     | Description                          |
| ---------- | ------------------------------------ |
| `terminal` | Rich-colored interactive output      |
| `json`     | Machine-readable JSON for CI/CD      |
| `markdown` | Human-readable Markdown              |
| `sarif`    | SARIF 2.1.0 for GitHub Code Scanning |
| `all`      | All formats combined                 |

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                        CVEA Workflow                        │
├─────────────────────────────────────────────────────────────┤
│  1. Scan      → Detect ecosystem & extract dependencies     │
│  2. Lookup    → Query OSV.dev for vulnerabilities           │
│  3. Context   → Find package usage in codebase              │
│  4. Fix       → Generate AI-powered migration plans         │
│  5. Test      → Validate in Docker sandbox                  │
│  6. Export    → Save sandboxed project                      │
│  7. Report    → Generate final report                       │
└─────────────────────────────────────────────────────────────┘
```

## Development

```bash
# Install dev dependencies
uv sync --all-extras

# Run linter
uv run ruff check src/

# Run tests
uv run pytest tests/
```

## Security Notes

- **Never commit `.env`** — It's in `.gitignore` for a reason
- **API keys are sensitive** — Use environment variables, not config files
- **Sandbox isolation** — Tests run in Docker containers to prevent system pollution

## License

MIT
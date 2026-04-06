# CVEA Developer Documentation

## Overview

CVEA (CVE Analyzer) is an agentic AI vulnerability scanner that detects vulnerabilities in software projects, generates AI-powered migration plans with breaking changes analysis, and validates fixes in isolated Docker sandboxes.

## Architecture

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                              CLI Entry Point                                │
│                              cvea/cli.py                                    │
└─────────────────────────────────────────────────────────────────────────────┘
                                      │
                                      ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                        LangGraph Workflow (orchestrator)                    │
│                        orchestrator/graph.py                                │
│                                                                             │
│  scan → lookup → code_context → fix → (test → fix_loop)* → export → report  │
└─────────────────────────────────────────────────────────────────────────────┘
                                          │
          ┌───────────┬───────────────────┼─────────────┬───────────┐
          ▼           ▼                   ▼             ▼           ▼
     ┌─────────┐ ┌─────────────┐    ┌──────────┐    ┌─────────┐ ┌─────────┐
     │ Scanner │ │Vulnerability│    │  Fixer   │    │ Sandbox │ │ Report  │
     │         │ │   Lookup    │    │          │    │         │ │         │
     └─────────┘ └─────────────┘    └──────────┘    └─────────┘ └─────────┘
```

## Module Structure

### 1. CLI (`cvea/cli.py`)

Entry point using Typer. Handles:
- Command-line argument parsing
- Configuration loading
- Async workflow execution
- Report generation and display

**Key functions:**
- `main()` - Primary command
- `_run_scan()` - Async workflow runner

### 2. Orchestrator (`cvea/orchestrator/`)

LangGraph-based workflow management.

#### `graph.py`
Defines the workflow graph using LangGraph's `StateGraph`.

**Workflow nodes:**
1. `scan` - Detect ecosystem and extract dependencies
2. `lookup` - Query OSV.dev for vulnerabilities
3. `code_context` - Find package usages in codebase
4. `fix` - Generate AI-powered migration plans
5. `test` - Validate in Docker sandbox (optional)
6. `fix_loop` - Retry failed fixes (optional)
7. `export` - Save sandboxed project
8. `report` - Generate final report

**Graph structure:**
```
Without testing:  scan → lookup → code_context → fix → report
With testing:     scan → lookup → code_context → fix → test
                                                       ↓
                                                    fix_loop (if failed)
                                                       ↓
                                                     export → report
```

#### `nodes.py`
Implements each workflow node as an async function.

**State management:**
- Uses `AgentState` TypedDict (defined in `state.py`)
- State passed between nodes as dictionary
- Each node returns updates to merge into state

#### `state.py`
Defines the workflow state schema:

```python
AgentState = TypedDict("AgentState", {
    "repo_path": str,
    "ecosystem": str,
    "deps": list[Dependency],
    "vulns": list[Vulnerability],
    "code_context": dict[str, str],
    "plans": list[MigrationPlan],
    "test_results": dict[str, TestResult],
    "fix_attempts": int,
    "sandbox_exports": dict[str, str],
    "report": ScanReport | None,
    "done": bool,
})
```

### 3. Scanner (`cvea/scanner/`)

Dependency detection across ecosystems.

#### `base.py`
- `detect_ecosystem(repo_path)` - Detect project type
- `scan_repository(repo_path)` - Extract all dependencies

#### Ecosystem-specific scanners:
- `python.py` - Parses `requirements.txt`, `pyproject.toml`
- `npm.py` - Parses `package.json`
- `go.py` - Parses `go.mod`
- `rust.py` - Parses `Cargo.toml`

**Output:** List of `Dependency` objects with:
- `ecosystem` - Package manager (pypi, npm, go, etc.)
- `name` - Package name
- `version` - Version string
- `is_direct` - Whether direct or transitive dependency
- `manifest_path` - Source file

### 4. Vulnerability Lookup (`cvea/vulnerability/`)

#### `osv_client.py`
Primary vulnerability database client.
- Uses OSV.dev REST API
- `query_batch(deps)` - Batch query multiple packages
- Returns `Vulnerability` objects with:
  - ID, severity, CVSS score
  - Affected package/version
  - Fixed version (if available)
  - References and aliases

#### `nvd_client.py`
NIST National Vulnerability Database for enrichment.
- Optional API key for higher rate limits
- Used to enrich OSV results with additional CVSS data

### 5. Fixer (`cvea/fixer/`)

AI-powered migration planning.

#### `planner.py`
- `plan_migrations()` - Generate version upgrade plans
- Uses LLM to analyze breaking changes
- Returns `MigrationPlan` objects with:
  - Package, current/target versions
  - Step-by-step migration instructions
  - Breaking changes list
  - Safety assessment

#### `code_context.py`
- `find_code_usages()` - Search codebase for package imports
- Provides context to LLM for better migration advice

#### `patcher.py`
- `generate_patches()` - Generate code changes for fix retries
- Used in fix_loop when tests fail

### 6. Sandbox (`cvea/sandbox/`)

Docker-based testing environment.

#### `runner.py`
- `SandboxRunner` - Manages Docker container lifecycle
- `run_tests()` - For each migration plan:
  1. Create container with base image
  2. Install original dependencies
  3. Run baseline tests
  4. Apply fix (upgrade package)
  5. Run tests again
  6. Compare results
- Returns `TestResult` with pass/fail status

**Images by ecosystem:**
- Python: `python:3.12-slim`
- npm: `node:20-slim`
- Go: `golang:1.21-slim`
- Rust: `rust:1.75-slim`

#### `dockerfile.py`
Generates Dockerfile content for exports.

#### `exporter.py`
- `export_sandboxed_project()` - Saves fixed project with Dockerfile

### 7. LLM (`cvea/llm/`)

AI model integration via LiteLLM.

#### `provider.py`
- `LLMProvider` - Unified interface for LLM calls
- `generate()` - Async streaming (for advanced use)
- `generate_sync()` - Sync streaming with live display
- Supports OpenRouter, OpenAI, Ollama

**Key features:**
- Streaming output to terminal
- Rich markdown rendering
- Error handling with graceful fallback

#### `prompts.py`
System prompts for different agents:
- `FIX_AGENT_PROMPT` - Migration planning instructions

### 8. Report (`cvea/report/`)

Multiple output format generators.

- `terminal.py` - Rich console output
- `json.py` - Machine-readable JSON
- `markdown.py` - Human-readable Markdown
- `sarif.py` - SARIF 2.1.0 for CI/CD integration
- `__init__.py` - `generate_report()` dispatcher

### 9. Config (`cvea/config.py`)

Configuration management using Pydantic.

**Config model:**
```python
Config
├── TestingConfig
│   └── DockerConfig (timeout, memory_limit, network, cleanup)
└── LLMConfig (provider, model, base_url, api_key, temperature)
```

**Loading order:**
1. Load `.env` file (API keys)
2. Load `.cvea.yaml` (non-sensitive config)
3. CLI flags override

### 10. Types (`cvea/types.py`)

Pydantic models for all data structures:

- `Dependency` - Package info
- `Vulnerability` - CVE/advisory info
- `MigrationPlan` - Upgrade plan
- `TestResult` - Test execution results
- `ScanReport` - Final aggregated report

### 11. MCP Server (`cvea/mcp/server.py`)

Model Context Protocol server for AI assistant integration.

## Data Flow

### 1. Scan Phase

```
Input: /path/to/repo
  ↓
detect_ecosystem() → "pypi"
  ↓
scan_repository() → [Dependency(name="requests", version="2.31.0"), ...]
  ↓
Output: deps[], ecosystem="pypi"
```

### 2. Lookup Phase

```
Input: deps[]
  ↓
OSVClient.query_batch() → {key: [Vulnerability, ...]}
  ↓
Output: vulns[]
```

### 3. Code Context Phase

```
Input: vulns[]
  ↓
For each vulnerable package:
  find_code_usages() → code snippets
  ↓
Output: code_context{key: usages}
```

### 4. Fix Phase

```
Input: vulns[], code_context{}, ecosystem
  ↓
plan_migrations() with LLM
  → For each vulnerable package:
    → Determine target version (highest fixed version)
    → Call LLM for detailed migration plan
    → Parse LLM response into steps
  ↓
Output: plans[]
```

### 5. Test Phase (if enabled)

```
Input: plans[], deps[], ecosystem
  ↓
For each plan:
  → Docker: Install original deps
  → Run baseline tests
  → Apply fix (upgrade package)
  → Run tests again
  → Compare results
  ↓
Output: test_results{}
```

### 6. Export Phase

```
Input: test_results, plans
  ↓
For each successful test:
  → Copy project to export directory
  → Add Dockerfile
  → Record export path
  ↓
Output: sandbox_exports{}
```

### 7. Report Phase

```
Input: all collected data
  ↓
Aggregate into ScanReport
  ↓
Format based on --format flag
  ↓
Output: Terminal/JSON/Markdown/SARIF
```

## Key Design Decisions

### 1. LangGraph for Workflow

Using LangGraph's `StateGraph` provides:
- Built-in state management
- Conditional edges for retry logic
- Easy to extend with new nodes

**Why not plain async/await?**
- Structured state transitions
- Built-in checkpointing (can resume interrupted scans)
- Conditional flow control

### 2. OSV.dev as Primary Source

- Free, no API key required
- Covers multiple ecosystems
- Good coverage of Python, npm, Go, Rust
- Provides fixed versions directly

### 3. Pre-built Docker Images

**Alternative considered:** Build custom Dockerfiles per project
**Problem:** Extremely slow for large projects (matplotlib takes ~30 min to build)
**Solution:** Use pre-built images with volume mounts, run pip install in container

### 4. LLM Fallback

When LLM fails:
- Gracefully continue with basic migration plans
- Show error in terminal but don't crash
- Fall back to simple "Update X to Y" instructions

### 5. Environment-based API Keys

- API keys in `.env` (gitignored)
- Non-sensitive config in `.cvea.yaml`
- Clear separation between dev config and secrets

## Adding New Ecosystems

### 1. Scanner

Create `scanner/<ecosystem>.py`:
```python
def parse_<ecosystem>(path: Path) -> list[Dependency]:
    # Parse manifest file
    return deps
```

Update `scanner/__init__.py`:
```python
from cvea.scanner.<ecosystem> import parse_<ecosystem>
```

### 2. Sandbox

Update `sandbox/runner.py`:
```python
ECOSYSTEM_IMAGES = {
    ...
    "<ecosystem>": "image:tag",
}
TEST_COMMANDS = {
    ...
    "<ecosystem>": "test command",
}
```

### 3. Report (if needed)

Add format handler in `report/__init__.py` if new output format needed.

## Testing

Run tests:
```bash
uv run pytest tests/ -v
```

Test structure:
- `tests/conftest.py` - Fixtures for temp repos, sample data
- `tests/test_scanner.py` - Scanner tests
- `tests/test_vulnerability.py` - OSV client tests
- `tests/test_config.py` - Config loading tests
- `tests/test_report.py` - Type/serialization tests

## Configuration Files

```
.cvea.yaml          # Non-sensitive config (can be versioned)
.env                # API keys (never commit!)
.env.example        # Template for users
README.md           # User-facing docs
docs/DEVELOPMENT.md # This file
```

## CLI Usage

```bash
# Basic scan
cvea main /path/to/repo

# With sandbox testing
cvea main /path/to/repo --test

# JSON output
cvea main /path/to/repo -f json -o ./reports

# All formats
cvea main /path/to/repo -f all -o ./reports

# With NVD API key
cvea main /path/to/repo --nvd-key YOUR_KEY
# or
export NVD_API_KEY=YOUR_KEY
cvea main /path/to/repo
```

## Environment Variables

| Variable | Description |
|----------|-------------|
| `OPENROUTER_API_KEY` | OpenRouter API key (recommended) |
| `OPENAI_API_KEY` | OpenAI API key (alternative) |
| `OLLAMA_BASE_URL` | Ollama base URL for local models |
| `NVD_API_KEY` | NVD API key (optional, for higher rate limits) |

## Common Issues

### 1. LLM Rate Limiting
- Use your own API key instead of free tier
- OpenRouter free tier has strict limits

### 2. Docker Not Available
- Install Docker Desktop
- Ensure daemon is running
- Use `--test` flag only when Docker available

### 3. Large Projects
- First scan may take time (OSV API rate limits)
- Use `--test` sparingly (creates containers)

## Extending CVEA

### Adding a New Report Format

1. Create `report/<format>.py` with:
   - `generate_<format>_report(report: ScanReport, output_dir: str) -> list[Path]`
2. Update `report/__init__.py` to dispatch to new format

### Adding a New Vulnerability Source

1. Create `vulnerability/<source>_client.py`
2. Implement similar interface to `osv_client.py`
3. Update `lookup_vulnerabilities()` in `vulnerability/__init__.py`

### Customizing LLM Behavior

Edit `llm/prompts.py`:
- `FIX_AGENT_PROMPT` - Controls migration plan generation
- Add new prompts for different use cases

## Performance Considerations

- **OSV queries:** Batch to reduce round-trips (1000 deps per batch)
- **LLM calls:** One per vulnerable package (not per vulnerability)
- **Docker:** Reuse containers where possible, cleanup after tests
- **State:** LangGraph handles memory efficiently

## Security Notes

- Never log API keys
- Sandbox is isolated but don't run untrusted code without containment
- `.env` is gitignored for a reason
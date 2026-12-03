# AgentFactory
<!-- version: 3.0.0 -->

A Python CLI (`agentfactory-gen`) for building, packaging, and deploying AI agents
as portable, framework-agnostic units. The web platform lives at
[agentfactory-webapp](https://github.com/matheusmlopess/agentfactory-webapp) (private).

AgentFactory provides a **Unified AI Harness**: a single `.ai/` directory, with `.ai/AgentFactory.md` as the source of
truth, that any AI coding tool can work from. Each tool reads a brief compiled for it (`AGENTS.md` by default, the
vendor-neutral open standard; `CLAUDE.md`, `GEMINI.md`, `QWEN.md`, Cursor and Copilot rules, … or a tool you define)
while sharing the same skills, rules and agent manifest. See [docs/ADAPTERS.md](docs/ADAPTERS.md). `agentfactory-gen orchestrate` runs those CLI agents together through
workflows (sequential, dag and checkpoint modes; delegate steps planned by a supervisor agent; nested runs).

---

## Project Layout

```
project/                         (agentfactory-gen init --adapters agents-md,claude)
├── AGENTS.md  → .ai/adapters/agents-md/brief.md   ← Codex, Kimi, OpenCode, Copilot, Cursor, … read this
├── CLAUDE.md  → .ai/adapters/claude/brief.md      ← Claude Code reads this
├── .claude    → .ai/adapters/claude/
│                (other tools add GEMINI.md, QWEN.md, .cursor/rules/…, see docs/ADAPTERS.md)
└── .ai/
    ├── AgentFactory.md          ← the source of truth + master compiled brief (preamble + registries + rules + commands)
    ├── agent-manifest.json      ← global agent registry + the active adapters
    ├── config/
    │   └── completeness.json    ← per-adapter skill completeness thresholds
    ├── config/adapters.json     ← optional: your own tools (docs/ADAPTERS.md)
    ├── adapters/                ← one folder per active adapter
    │   ├── agents-md/ brief.md
    │   └── claude/    brief.md, settings.json, skills →, commands →
    ├── rules/        ← project constraints (compiled into every brief)
    ├── skills/       ← reusable SKILL.md specs + manifests
    ├── commands/     ← slash commands (Claude) + prompts (Codex)
    ├── agents/       ← deployed agent directories
    ├── memory/       ← milestones traceability matrix
    ├── reports/      ← skill completeness JSON reports
    └── scripts/      ← harness-doctor.sh, skill-completeness-check.py, …
```

Every adapter brief starts with a **Harness Identity Block** — a standard section
that maps the project's active adapter briefs and shared context paths, including a direct reference
to `.ai/AgentFactory.md`. Any agent picking up the project for the first time (or
after a CLI swap) can navigate the full harness immediately.

Every adapter brief also carries a **Project Context** section: the human-written
preamble from `.ai/AgentFactory.md`, budget-fitted per adapter (claude/gemini: 4 000
chars, codex: 2 000 chars). This closes the context gap that existed when switching
CLIs mid-project.

Each agent under `.ai/agents/<name>/` follows the **5-Directory Standard**:
`skills/` · `commands/` · `docs/` · `scripts/` · `orchestration/`

---

## Installation

Requires Python 3.11+. Install the CLI as an isolated tool. This works on systems whose Python is
"externally managed" (PEP 668: current Debian/Ubuntu, Homebrew), where a plain `pip install` is refused.

```bash
uv tool install agentfactory-gen            # recommended (https://docs.astral.sh/uv/)
uv tool install 'agentfactory-gen[api]'     # + the FastAPI backend (agentfactory-api)
uv tool upgrade agentfactory-gen

pipx install agentfactory-gen               # alternative
pipx upgrade agentfactory-gen
```

Inside a virtual environment, `pip install agentfactory-gen` works as usual. Wheels exist for Linux (x86_64,
aarch64), macOS and Windows x64; on other platforms pip builds from source, which needs Rust (below).

From source, for contributors. Building from source needs a Rust toolchain (https://rustup.rs, Rust 1.85+): the package compiles its Rust core
(`crates/craft-contracts`) on install.

```bash
git clone https://github.com/matheusmlopess/AgentFactory.git
cd AgentFactory
python3 -m venv .venv && .venv/bin/pip install -e ".[dev,api]"   # project venv for tests
uv tool install --editable .     # or: pipx install --editable .  → global agentfactory-gen runs this checkout
```

---

## MVP in one command

```bash
python3 -m venv .venv && .venv/bin/pip install -e ".[dev,api]"
PATH=$PWD/.venv/bin:$PATH scripts/e2e-local.sh
```

It starts a local API, creates an account and token, builds and publishes an agent, checks the registry lists it,
imports it into a second project with the checksum verified, and audits it. Deploying the API: [`docs/DEPLOY.md`](docs/DEPLOY.md).

## Quick Start

```bash
# 1. Initialise the harness in your project (default: AGENTS.md; name your tools with --adapters claude,kimi,…)
agentfactory-gen init

# 2. Deploy your first agent
agentfactory-gen deploy my-agent

# 3. Audit integrity
agentfactory-gen audit my-agent

# 4. Package into a Portable Unit
agentfactory-gen wrap my-agent

# 5. Import a remote agent in one step
agentfactory-gen import --from-git https://github.com/user/some-agent-repo

# 6. Serve another AI tool (see `agentfactory-gen adapter list --available`)
agentfactory-gen adapter add claude

# 7. Recompile all active adapter briefs
agentfactory-gen brief
```

Run these inside the project folder (the one that contains `.ai/`), or pass `--project-root <folder>`. Run from
somewhere else, a command tells you which projects are nearby instead of guessing.

---

## CLI Reference

### Setup & Adapters

```bash
agentfactory-gen init                              # scaffold .ai/ + AGENTS.md (vendor-neutral default)
agentfactory-gen init --adapters claude,kimi       # choose the AI tools (or 'none'; env: AGENTFACTORY_ADAPTERS)
agentfactory-gen init --project-root <path>        # target a different directory

agentfactory-gen adapter list [--available] [--json]   # active adapters / the whole catalogue
agentfactory-gen adapter add <id>…                 # serve more tools (agents-md, claude, codex, gemini, antigravity,
                                                   #   kimi, opencode, qwen, cursor, copilot, windsurf, cline, aider,
                                                   #   or your own from .ai/config/adapters.json)
agentfactory-gen adapter remove <id>…              # stop serving a tool (keeps your files and edited configs)
agentfactory-gen adapter add <name> \
  --check-completeness                             # also run skill completeness gate
agentfactory-gen adapter add <name> --strict       # exit non-zero if any skill fails threshold

agentfactory-gen brief                             # recompile all active adapter briefs
```

### Agent Lifecycle

```bash
agentfactory-gen deploy <name>               # scaffold a new agent
agentfactory-gen describe <name> --desc "…"  # set agent description
agentfactory-gen describe <name> --plan <p>  # set orchestration plan path
agentfactory-gen audit <name>                # check for missing files, broken deps, version drift
agentfactory-gen wrap <name>                 # compress agent into a Portable Unit ZIP
agentfactory-gen wrap <name> --out <dir>     # write ZIP to a specific directory
agentfactory-gen wrap <name> --sign ~/.ssh/id_ed25519   # also write <zip>.sig (SSH signature)
agentfactory-gen sign <zip> --key <ssh-key>   # sign an existing bundle
agentfactory-gen import <zip>                # unpack ZIP and register agent
agentfactory-gen import --from-git <url>     # clone repo, auto-retrofit, and import
agentfactory-gen import --from-registry <slug>  # download and install from public registry
agentfactory-gen import <zip|--from-registry ...> --require-signature [--signer <github-handle>] [--allowed-signers <file>]
agentfactory-gen export <name>               # patch a locally-edited agent back to its source repo (branch + PR)
agentfactory-gen export <name> --git <url>   # … to an explicit source; --no-push writes a .patch
agentfactory-gen login                       # sign in with a one-time code (saves ~/.agentfactory/token)
agentfactory-gen whoami / logout             # show the account / revoke the token
agentfactory-gen publish <name>              # upload wrapped agent to public registry
agentfactory-gen publish <name> --version <v> --tag <t>  # override version and add tags
agentfactory-gen uninstall <name>            # remove agent cleanly
# every command that reads or writes .ai/ accepts --project-root <path> (default: the current directory)
```

### Orchestration

```bash
agentfactory-gen orchestrate init                        # contract (.ai/config/orchestration.json) + example workflow
agentfactory-gen orchestrate list                        # workflows in the project and in deployed agents
agentfactory-gen orchestrate validate <workflow>         # check a workflow against the contract
agentfactory-gen orchestrate run <workflow> --dry-run    # print steps without executing
agentfactory-gen orchestrate run <workflow> --json       # run; RunResult as JSON (for nesting)
agentfactory-gen orchestrate run <workflow> --mode dag   # parallel by depends_on (up to policies.max_parallel)
agentfactory-gen orchestrate run <workflow> --mode checkpoint   # ask before each step; pauses (exit 3) when not approved
agentfactory-gen orchestrate run --resume <run-id>       # continue a paused checkpoint run (--yes approves the rest)

A `delegate` step asks the contract's `supervisor_agent` (claude) to plan its prompt as steps, which then run in place;
`escalate` re-plans a failed step the same way. Supervisor-written shell steps run only with
`policies.delegate_shell_steps: true`. An agent step with `"agent": "harness"` runs another workflow (its prompt is
the workflow name), up to `policies.max_delegate_depth` levels deep.
agentfactory-gen orchestrate convert <workflow> --to canonical|af   # craft-plan/0.1 (CRAFT ADR 0002) ⇄ .workflow.json
```

User guide: [`docs/orchestration.md`](docs/orchestration.md). Workflows are `.workflow.json` (AgentFactory) or `.plan.json` in the shared CRAFT format `craft-plan/0.1`; both load
anywhere a workflow is accepted. Steps run inside `--project-root`; evidence is written to `.ai/memory/orchestration-runs/`.
`claude` steps use your Claude subscription (API key variables are stripped); set
`AGENTFACTORY_CLAUDE_BACKEND=api` to use `ANTHROPIC_API_KEY` instead.
Design and roadmap: [`docs/DECISIONS-ORCHESTRATION.md`](docs/DECISIONS-ORCHESTRATION.md).

### Skills

```bash
agentfactory-gen import-skill <path>                  # import skill into .ai/skills/
agentfactory-gen import-skill <path> --to <agent>     # import into a specific agent
agentfactory-gen retrofit <path>                      # convert Claude/Gemini/Codex layout

# Skill completeness oracle
python3 .ai/scripts/skill-completeness-check.py --skill <name> --adapter <adapter>
python3 .ai/scripts/skill-completeness-check.py --agent <name> --adapter <adapter>
python3 .ai/scripts/skill-completeness-check.py --skill <name> --mode new   # new skill self-check [pro]
python3 .ai/scripts/skill-completeness-check.py --skill <name> --oracle-model sonnet
```

### Global flag

```bash
agentfactory-gen -q <command>               # suppress informational output (quiet mode)
```

---

## Key Features

### Compiled Per-Adapter Briefs (FormatSwitch)

Each active adapter receives a brief compiled to its format, for example:

| Adapter | Root file | Skill format |
|---------|-----------|-------------|
| agents-md (default), Kimi, OpenCode | `AGENTS.md` | Markdown table with path references |
| Claude | `CLAUDE.md` | Markdown table with path references |
| Codex | `AGENTS.md` + `CODEX.md` | Block declarations with `use when:` |
| Gemini | `GEMINI.md` | Tool-style blocks with `input:` |
| Cursor, Windsurf, Copilot, Cline | rule files under `.cursor/`, `.windsurf/`, `.github/`, `.clinerules/` | Markdown, with the front matter each tool needs |

The full catalogue, shared `AGENTS.md` ownership and how to add your own tool: [docs/ADAPTERS.md](docs/ADAPTERS.md).

Every brief includes a universal **Harness Identity Block** at the top — adapter
name, harness root, shared context paths, and a table of the project's active adapters so any agent
can navigate to the other briefs after a tool swap.

Recompile all active briefs: `agentfactory-gen brief`

### Project Context Injection & Master Brief

Every adapter brief gets a `## Project Context` section automatically — the
human-written preamble from `.ai/AgentFactory.md`, trimmed to fit the adapter's
character budget:

| Adapter | Context limit | Behaviour on overflow |
|---------|--------------|----------------------|
| Claude | 4 000 chars | Full preamble |
| Gemini | 4 000 chars | Full preamble |
| Codex | 2 000 chars | Truncated at paragraph boundary + `<!-- ⚠ context truncated -->` comment |

When truncation occurs and `AGENTFACTORY_LICENSE_KEY` is set, the completeness oracle
runs automatically during `agentfactory-gen brief` and prints the information-retention
score to stderr — no manual invocation needed:

```
⚠ preamble completeness: 74%
```

The check is **advisory only**: it never blocks compilation or changes brief content.
It tells you how much of the original preamble's meaning survived the truncation so
you can decide whether to shorten the preamble or raise the adapter's `context_char_limit`.

`AgentFactory.md` is also compiled as a **full master brief**: `agentfactory-gen brief`
upserts `<!-- @commands-start/end -->` and `<!-- @rules-start/end -->` sections so it
has the same richness as any adapter brief. Reading it directly gives a complete
picture of the project.

```bash
# After editing your project overview in .ai/AgentFactory.md:
agentfactory-gen brief
# → All adapter briefs updated with new preamble
# → AgentFactory.md updated with latest rules + commands
# → If truncation occurred and AGENTFACTORY_LICENSE_KEY is set:
#   ⚠ preamble completeness: X%  (printed to stderr, advisory)
```

Full reference: [`docs/FEATURE-AGENTFACTORY-MD-BRIEF.md`](docs/FEATURE-AGENTFACTORY-MD-BRIEF.md)

### Codex Study Docs

For a deeper view of Codex-specific project discovery, init behavior, and issue-ready
gap analysis, see:

- [`docs/STUDY-CODEX-PROJECT-MAPPING.md`](docs/STUDY-CODEX-PROJECT-MAPPING.md)
- [`docs/STUDY-CODEX-INIT-SCENARIOS.md`](docs/STUDY-CODEX-INIT-SCENARIOS.md)
- [`docs/STUDY-CODEX-GAP-MATRIX.md`](docs/STUDY-CODEX-GAP-MATRIX.md)

### Gemini Study Docs

For the Gemini adapter alignment study and the bridge plan for moving from the
legacy `tools` / `config.json` layout to Gemini-native conventions, see:

- [`docs/STUDY-GEMINI-ALIGNMENT.md`](docs/STUDY-GEMINI-ALIGNMENT.md)

### Skill Completeness Oracle

A two-phase Claude Haiku oracle that verifies a trimmed `SKILL.md` preserves all
functional capability of the original. Supports global skills, agents, and new
uncommitted skills via Phase 0 auto-trim.

```bash
# Existing committed skill (free)
python3 .ai/scripts/skill-completeness-check.py \
  --skill git-versioning --adapter claude

# New/uncommitted skill self-check (pro)
python3 .ai/scripts/skill-completeness-check.py \
  --skill my-new-skill --mode new --adapter claude

# All skills in an agent (pro)
python3 .ai/scripts/skill-completeness-check.py \
  --agent test-agent --adapter claude

# Higher accuracy
python3 .ai/scripts/skill-completeness-check.py \
  --skill git-versioning --oracle-model sonnet
```

Phase 1 extracts **functional atoms** (commands, decision paths, error cases,
constraints) from the original using ephemeral prompt cache. Phase 2 verifies each
atom is present in the trimmed version. Score ≥ threshold → pass.

**Modes:** `--mode auto` (default, detects new vs committed) · `--mode new` (force
Phase 0 trim) `[pro]` · `--mode diff` (force git baseline, fails if no baseline)

**Models:** Haiku ~1× cost (default) · Sonnet ~6× · Opus ~20×

Per-adapter thresholds in `.ai/config/completeness.json`:

```json
{ "completeness": { "thresholds": { "claude": 90, "codex": 95, "gemini": 90 } } }
```

Integrated into: pre-commit hook · dedicated CI job · `adapter add --check-completeness`

Full how-to: [`docs/HOWTO-COMPLETENESS-CHECK.md`](docs/HOWTO-COMPLETENESS-CHECK.md)

### Harness Doctor

Live health check for the `.ai/` harness:

```bash
bash .ai/scripts/harness-doctor.sh            # structural checks
bash .ai/scripts/harness-doctor.sh --completeness  # + semantic skill checks (requires API key)
bash .ai/scripts/harness-doctor.sh --ci       # machine-readable for CI
```

Exit codes: `0` clean · `1` warnings · `2` critical violations

### `--from-git` Import

```bash
agentfactory-gen import --from-git https://github.com/user/repo
```

Clones, reads `README.md` and `CLAUDE.md` for descriptions, auto-detects and applies
the correct retrofit profile, creates `skill-manifest.json` stubs, and registers the
result in the harness.

---

## CI/CD

| Trigger | Workflow | What runs |
|---------|----------|-----------|
| Push / PR to `main` | `ci.yml` | ruff lint → pytest (3.11 + 3.12) → coverage ≥ 80% → harness-doctor |
| Push / PR (SKILL.md changed) | `skill-completeness.yml` | two-phase completeness oracle per skill |
| Push to `main` | `issue-tracker.yml` | regenerate `docs/ISSUE-PRIORITY.md` |
| `git tag v*` | `release.yml` | tag must equal `v` + pyproject version and have a CHANGELOG section → tests → build → GitHub Release → PyPI |

`main` is the only long-lived branch. PRs from stacked branches get CI once they target `main`.

### Versioning

- The **package version** lives only in `pyproject.toml` (`agentfactory-gen --version`,
  `agent_gen.__version__` and the API version read it). PyPI releases: 0.3.1 → 0.4.0 → **0.5.0**.
- `<!-- version: X.Y.Z -->` markers at the top of Markdown files are **document versions**
  (bumped when that file changes), not the package version.
- Tags `v2.0.0`–`v2.8.0` were internal milestone tags from April 2026; they were never
  published to PyPI.

---

## Documentation

| Doc | What it covers |
|-----|---------------|
| [`docs/FEATURE-WORKFLOW.md`](docs/FEATURE-WORKFLOW.md) | 8-step feature lifecycle (issue → branch → implement → CI → PR → merge → milestones → report) |
| [`docs/SKILL-COMPLETENESS-SPEC.md`](docs/SKILL-COMPLETENESS-SPEC.md) | Two-phase oracle, CLI reference, all integration points |
| [`docs/HOWTO.md`](docs/HOWTO.md) | Workflow diagrams: deploy, retrofit, wrap, import, uninstall |
| [`docs/FEATURE-AGENTFACTORY-MD-BRIEF.md`](docs/FEATURE-AGENTFACTORY-MD-BRIEF.md) | Master brief & project context injection: workflow diagrams, gap analysis, CLI switch walkthrough |
| [`docs/FEATURE-HARNESS-IDENTITY.md`](docs/FEATURE-HARNESS-IDENTITY.md) | Cross-adapter navigation block: how it works, swap walkthrough |
| [`docs/FEATURE-REGISTRY-CLI.md`](docs/FEATURE-REGISTRY-CLI.md) | Registry CLI commands: `publish` upload flow, `import --from-registry` download flow, all scenarios |
| [`docs/FEATURE-DOC-TEMPLATE.md`](docs/FEATURE-DOC-TEMPLATE.md) | Blank template — every new feature ships one of these |
| [`docs/ISSUE-PRIORITY.md`](docs/ISSUE-PRIORITY.md) | Live issue priority + wave map (auto-regenerated on every merge) |
| [`docs/SPEC.md`](docs/SPEC.md) | Technical specification: manifest schema, intelligence layer |
| [`docs/HOWTO-COMPLETENESS-CHECK.md`](docs/HOWTO-COMPLETENESS-CHECK.md) | All completeness check modes: skill, agent, new-skill, model selection |

---

## Contributing

Install dev dependencies and git hooks:

```bash
pip install -e ".[dev]"
cp .ai/scripts/pre-commit-completeness.sh .git/hooks/pre-commit
chmod +x .git/hooks/pre-commit
```

Every contribution follows the 8-step lifecycle in `docs/FEATURE-WORKFLOW.md`.
Features that introduce new public behaviour must ship with a `docs/FEATURE-<name>.md`.

---

## Registered Agents
<!-- @agent-registry:start -->
- **security-review**: Produces dated REVIEW-SECURITY-ARCHITECTURE-YYYY-MM-DD.md reports: component matrix, Mermaid diagrams, SEV-classified security findings, design gaps, and a prioritised recommendations table. (See: `.ai/agents/security-review/docs/SKILL-SECURITY-REVIEW.md`)
- **test-agent**: Manual Description
- **test-claude-agent**: AgentFactory-powered agent demonstrating a minimal Claude-native agent layout. (See: `.ai/agents/test-claude-agent/docs/CLAUDE.md`)
- **test-intel-agent**: AgentFactory-powered agent demonstrating intelligence-layer features: dependency detection and skill manifest parsing. (See: `.ai/agents/test-intel-agent/docs/CLAUDE.md`)
<!-- @agent-registry:end -->

## Available Skills
<!-- @skills-registry:start -->
- **diff-visualizer**: Generates HTML diff reports visualizing what changed between two versions of the repo. (See: `.ai/skills/diff-visualizer/SKILL.md`)
- **git-versioning**: Manages project-wide versioning and repo-state.md updates. (See: `.ai/skills/git-versioning/SKILL.md`)
- **issue-tracker**: Regenerates the issue priority report and dependency matrix from live GitHub data. (See: `.ai/skills/issue-tracker/SKILL.md`)
<!-- @skills-registry:end -->

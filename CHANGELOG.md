# Changelog
<!-- version: 2.13.0 -->

## [Unreleased]

### Added
- **Vendor-neutral adapters** (#240): an adapter catalogue (built-ins, then `~/.agentfactory/adapters.json`, then
  `.ai/config/adapters.json`) so any AI tool can be served without a release. New built-ins: `agents-md` (the
  vendor-neutral `AGENTS.md`), `kimi`, `opencode`, `qwen`, `cursor`, `copilot`, `windsurf`, `cline`, `aider`.
  `adapter add` takes several ids; new `adapter remove` and `adapter list [--available] [--json]`. See
  `docs/ADAPTERS.md`.
- Release gate: a major release (0.x: a minor bump) must carry a `User tests:` line in its CHANGELOG section
  (`scripts/release_checks.py`, run by the release workflow; CRAFT ADR 0008).
- Canonical plans (`craft-plan/*`) are validated by the Rust core (`crates/craft-contracts`, CRAFT ADR 0006), on both
  `orchestrate validate` and loading. The same crate checks plans and run records in the webapp (WebAssembly).

### Changed
- **`init` creates only what you ask for** (#240): `--adapters a,b` (or `none`; `AGENTFACTORY_ADAPTERS` for agents and
  CI); the default is `agents-md` (`AGENTS.md`) instead of all four of Claude/Codex/Gemini/Antigravity. The active
  adapters are recorded in `.ai/agent-manifest.json`; projects without the record keep their adapters. `--primary` is
  deprecated (it still creates the classic four, as it always did). Brief identity tables list only active adapters.
- Root instruction files are written by `init`, `adapter add/remove` and `brief` (not on every deploy), one owner per
  shared file (`AGENTS.md`); your own files and links are never replaced.
- `harness-doctor.sh` and `skill-completeness-check.py` read adapters and limits from the catalogue (the doctor no
  longer looks for the retired `gemini/tools`).
- **The Rust core is compiled into agentfactory-gen** (`agent_gen._contracts`, maturin build backend; CRAFT ADR 0006
  R2). Releases publish one wheel per platform to PyPI and the GitHub release (Linux x86_64/aarch64, macOS universal2,
  Windows x64; abi3, Python 3.11+), built by `.github/workflows/wheels.yml`. Installing from source (the sdist,
  `pip install -e .`, `pipx install .`) needs a Rust toolchain. There is no separate `craft_contracts` package.
- The Python copy of the canonical-plan checks (`canonical_issues`) is gone: the Rust core is the only implementation,
  and `AGENTFACTORY_CONTRACTS` no longer exists. `orchestrate validate` prints `(craft-plan/0.1)` again.
- The API image (`Dockerfile.api`) builds the wheel with Rust in its build stage.
- Run records carry `"format": "craft-run/0.1"` (`run.json` and `orchestrate run --json`), the shared CRAFT
  run-record contract. The CRAFT conformance fixtures are vendored in `src/tests/fixtures/craft/` and tested.

### Fixed
- `adapter add` compiled briefs without the `AgentFactory.md` project context; it now uses the same path as `brief`.
- Commands run outside a project (the folder with `.ai/`) now say so instead of printing a `FileNotFoundError`
  traceback: the error names the project you're inside, or the projects below the current folder (marking those that
  have the agent), and how to run it there. `deploy` and `import` no longer create a stray `.ai/` outside a project.
  A misspelled agent name lists the agents that exist. (Found in user testing.)
- `wrap --out <folder>` creates the folder when it doesn't exist, instead of failing with `[Errno 2]`.
- `import <file>` of something that isn't a ZIP is a one-line error ("is not a Portable Unit ZIP"), not a traceback.
- The agent registry in README and the briefs links to the first doc an agent lists in `resources.docs` that
  exists, and omits the link when there is none, instead of a `docs/CLAUDE.md` that usually doesn't exist (#198).
- `orchestrate validate` / `run` reject a canonical plan of an unknown version (`craft-plan/9.9`) instead of reading
  it as an af-workflow. The CRAFT plan fixtures are vendored in `src/tests/fixtures/craft/` and tested.
- `orchestrate run --dry-run` no longer calls the supervisor agent: a step that fails in a dry run (policy
  refusal or failed `expects`) with `remediation: escalate` is marked failed instead of re-planned.

## [v0.5.0] - 2026-11-26

Highlights: the `orchestrate` track is complete (milestone `0.5.0 orchestrate`).
- Workflows load and save in the shared CRAFT plan format `craft-plan/0.1` (`orchestrate convert`).
- New `dag` (parallel) and `checkpoint` (approve, pause, resume) execution modes.
- Supervisor-planned `delegate` steps and working `escalate` re-planning. Planned shell steps are opt-in.
- Workflows ship inside Portable Units and run as `<agent>/<name>`. Live tests cover claude, codex and agy, and
  `docs/orchestration.md` is the user guide.

Also: the library and CLI are split into packages (`agent_gen/core/`, `agent_gen/commands/`), and CI is
hardened (mypy, CodeQL, pip-audit, Dependabot). Import is safer: the gate covers every workflow dialect.

### Added (orchestrate PR4, #197)
- Portable Units carry workflows: `audit` warns about workflows in `orchestration/` that do not load, and
  `orchestration_plan` defaults to the unit's first workflow. `orchestrate run <agent>/<name>` runs them.
- `docs/orchestration.md`: the user guide (files, modes, supervisor steps, contract, units, exit codes).
- Live tests (`pytest -m live`): a one-step workflow per CLI (claude, codex, agy) through the default contract.

### Security
- The import gate now also flags shell steps in `.plan.json` and `.md` workflows, not only `.workflow.json`.

### Added (orchestrate PR3, #196)
- `delegate` steps: the contract's `supervisor_agent` plans the step's prompt as a JSON list of steps, which are
  validated against the contract, given prefixed ids and run in place (one re-prompt on a bad reply).
- `escalate` remediation works: a failed step is re-planned from its evidence and replaced, up to
  `max_remediation_rounds`.
- New policies `delegate_shell_steps` (default `false`: supervisor-written shell commands never run unless the
  project opts in) and `max_delegate_steps` (12).
- Nested harness runs (`"agent": "harness"`) are covered by tests, including the `max_delegate_depth` guard.

### Added (orchestrate PR2, #195)
- `dag` mode: steps run as soon as their `depends_on` finish, up to `policies.max_parallel` in parallel. A
  failed dependency blocks its dependents, `skip` lets them run, `abort` stops new work.
- `checkpoint` mode: asks before every step after the first (or pauses when nobody can answer), saves
  `state.json` next to the run's evidence and exits with code 3; `orchestrate run --resume RUN_ID` continues,
  `--yes` approves every step.
- Dependency cycles are rejected when a workflow loads (`Workflow.topological_order`).

### Added (orchestrate, #194)
- Canonical plans: `orchestrate` reads and writes `craft-plan/0.1` (CRAFT ADR 0002) next to its own
  `.workflow.json`. `.plan.json` files load everywhere a workflow is accepted; `orchestrate convert --to
  canonical|af` converts; `validate` shows the dialect. `x-*` keys round-trip, `agy` maps to `antigravity`,
  step ids are checked, and the plan revision travels in `x-af.version`.
- Steps can name a `provider` and a `model`. SDK providers (`anthropic`, `openai`) load but are refused by the
  CLI executor; `model` reaches the CLI through the agent's new `model_args` (claude `--model`, codex `-m`).

### Changed (CLI structure, #190)
- `cli.py` (2,046 lines) is split into `agent_gen.commands`: `project` (init, adapter, brief), `agents`
  (deploy, describe, uninstall, audit, wrap, sign, publish, retrofit), `account`, `transfer` (import,
  import-skill, export) and `orchestrate`, plus shared `_group`, `_paths`, `_remote`, `_sources`.
  `agent_gen.cli` stays the entry point and re-exports the old names.
- `deploy`, `describe`, `uninstall`, `audit`, `wrap` and `publish` take `--project-root` like the other commands.
  `Librarian.sync()` / `uninstall()` update the agent's own project instead of the current directory.
- `import` is a short driver over named steps (source → verify → inspect → gate → install).
- The whole `agent_gen` package is type-checked (mypy) and linted without per-file exceptions.

### Fixed
- `import --from-registry` / `--from-git` left the downloaded or cloned bundle behind when the target already
  existed, the checksum file was missing, the bundle was invalid or the audit failed.
- `audit --fix` / `wrap` on an agent outside the current directory synced the wrong project's registry.

### Changed (library structure, #189)
- `librarian.py` (1,812 lines) is split into `agent_gen.core`: `constants`, `safety`, `text`, `briefs`, `oracle` and
  the `Librarian` mixins `manifest`, `skills`, `retrofit`, `registry`, `harness` (largest module: 385 lines).
  `agent_gen.librarian` remains the public import surface (facade + re-exports).
- The two skill-import code paths share one implementation (`_install_skill`).
- The library no longer prints or imports click: it logs through `logging`, and the CLI shows those warnings
  (`--quiet` hides them). Broad `except Exception` blocks are narrowed to the errors they handle and log what
  they skip; the few deliberate catch-alls (rollback, optional oracle, per-adapter brief) are documented.
- `core/` and `librarian.py` are type-checked (mypy).

### Fixed
- `import`'s pre-unpack inspection silently skipped ZIP members it could not read, so an unreadable file was never
  flagged as executable. Such members are now gated like scripts.

### Changed (code style, #191 part 2)
- ruff 0.16 with an explicit rule set in `[tool.ruff.lint]` (upgrades can no longer change what CI enforces) and
  `ruff format` (line length 120) checked in CI. The reformat commit is listed in `.git-blame-ignore-revs`.
- Re-raised errors keep their cause (`raise … from exc`); `StepStatus` is a `StrEnum`.
- Broad `except` handling and structural lint findings in `librarian.py` / `cli.py` are deferred to their split
  (#189, #190) via per-file ignores.

### Security
- `filelock` floor raised to `>=4.2.1,<5`: the old `<4` cap kept installs on 3.x versions with 8 published
  advisories (found by the new pip-audit job).

### Changed (CI, #191)
- New CI gates: mypy (`orchestrate/`, `api/`, `signing.py`, configured in `[tool.mypy]`), `api/openapi.json`
  drift check, tests without the `[api]` extra, pip-audit, and weekly + per-PR CodeQL (security-extended).
- Dependabot for pip and GitHub Actions (grouped weekly PRs). Every `actions/*` step is pinned to a commit SHA
  and `setup-python` caches pip.

### Fixed (import safety, #146)
- `import` is all-or-nothing: the agent's `source` record is written while the bundle is still staged, and
  if registration fails after the move the agent folder is removed again and the import is reported as
  rolled back. A failed audit also cleans up the `--from-git` temp clone.
- `init`'s project manifest and SKILL.md → `skill-manifest.json` reconciliation use atomic writes.

### Added
- **Publisher signatures** (#144), using SSH signatures (`ssh-keygen -Y`, namespace `agentfactory-unit`):
  `wrap --sign <key>` / `sign <zip>` write `<zip>.sig`; `publish` uploads it and the registry returns it with
  each version. `import` verifies it before unpacking — against `github.com/<signer>.keys` (registry imports
  default to the unit's publisher) or an OpenSSH `--allowed-signers` file — and `--require-signature` refuses
  unsigned bundles. A tampered ZIP, the wrong signer or a signature made for another purpose fails.

### Added
- `scripts/e2e-local.sh`: the MVP walkthrough against a local API (account + token → publish → registry
  → `import --from-registry` with checksum → audit → duplicate version refused); runs in CI (#204).
- `deploy/vps/`: production compose (API + Caddy with automatic HTTPS), `.env.example`, `backup.sh`
  (online SQLite backup + registry ZIPs); runbook in `docs/DEPLOY.md` (#203).
- `agentfactory-api users add` creates a local account (never collides with a GitHub login) for local
  stacks and support.

### Fixed
- Default `WEBAPP_URL` includes the webapp's `/AgentFactory` base path, so device-login links open the
  right page.

### Fixed
- `import --from-git` imports a repo's own Portable Unit (`agent/agent-manifest.json` or a root
  `agent-manifest.json` with `resources`) exactly as declared, instead of re-deriving it and keeping only
  the scripts. docs-system now imports 4 skills, 4 commands, 1 doc and 4 scripts, the same as its ZIP
  (#179). An incomplete manifest is a clear error. `export` uses the same detection.

### Changed (API deployment, #192 MVP scope)
- `Dockerfile.api`: two-stage build installing a wheel (no `pip -e`), non-root user (uid 10001),
  `/data` volume for the SQLite database and registry ZIPs, healthcheck, `--proxy-headers`.
- `docker-compose.yml`: the unused Postgres service is gone; the dev stack runs the mounted source with
  reload and `AGENTFACTORY_ENV=dev`. SQLite on a volume is the supported database for now.
- JWT library: `python-jose` (unmaintained) replaced by `PyJWT`; tokens must carry `exp` and `sub`.

### Changed
- One API base-URL setting (#202): the CLI and the completeness oracle read `AGENTFACTORY_API_URL`
  (default `https://api.agentfactory.dev`, which also serves the registry). `AGENTFACTORY_REGISTRY_URL`
  still works for one release and prints a deprecation warning. The old default host
  `https://agentfactory.dev` is no longer used.

### Added
- **Registry API** (#193): `POST /registry/publish` (multipart `manifest` + `file`, Bearer token or session),
  `GET /registry` (list/search), `GET /registry/{name}`, `GET /registry/{name}/{version}` and
  `GET /registry/{name}/{version}/download`. Units belong to their first publisher, versions are immutable
  (409 on re-publish), the server stores each ZIP's sha256 and checks that the archive's
  `agent-manifest.json` names the unit. Storage: `REGISTRY_STORAGE_DIR`; download links use `API_PUBLIC_URL`.
- API tokens for the CLI (`api_tokens`, hashed, 90-day default TTL): `agentfactory-api tokens add|revoke`
  until device login (#201) issues them; write the token to `~/.agentfactory/token`.
- `python-multipart` joins the `[api]` extra.
- **Device login** (#201): `agentfactory-gen login` shows a one-time code; the user approves it on the
  webapp's `/device` page (`POST /auth/cli/approve`, session only); `login` polls `/auth/cli/poll` and
  saves the issued API token to `~/.agentfactory/token` (mode 600). `whoami` shows the account,
  `logout` revokes the token (`POST /auth/cli/logout`) and deletes it. Codes expire after 10 minutes,
  are single-use, stored hashed, and capped at 1,000 pending. `GET /auth/me` also accepts a Bearer token.
  The poll route also answers `GET ?device_code=` (the harness client).

## [v0.4.0] - 2026-11-04

First PyPI release since 0.3.1. From now on the package version lives only in `pyproject.toml`;
the `v2.x` sections below were internal milestone tags (never published to PyPI) and their changes
ship in 0.4.0 as well.

### Added
- **Orchestration (PR1 of 4)**: `agentfactory-gen orchestrate init|list|validate|run` runs CLI agents
  (claude, codex, agy, nested harness) through workflows under a project contract
  (`.ai/config/orchestration.json`), with remediation policies, `expects` checks and evidence in
  `.ai/memory/orchestration-runs/`. Sequential mode; DAG/checkpoint and delegation follow (#183).
- **Antigravity CLI (`agy`) adapter** alongside Gemini CLI, with a retrofit profile (#181).
- **`agentfactory-gen export <name>`** — patch a locally-modified agent back to its
  source-of-truth git repo (the inverse of `import`). Clones the source, applies this
  project's `.ai/agents/<name>/` over the agent's location (auto-detected `agent/`
  subpath or repo root), commits on `agentfactory/export-<name>`, pushes, and opens a PR.
  - `--git URL` (default: the source recorded at import) · `--subpath` · `--branch` ·
    `-m/--message` · `--no-push` (writes a `.patch`) · `--no-pr`.
  - `import` now records the source (`{"git": url}` / `{"registry": slug}`) in the agent
    manifest so `export` defaults to it.
  - `--git` accepts local paths / `file://` (offline + testable).
- `agentfactory-gen publish` and `import --from-registry` (#82, #129).
- Completeness oracle extended to preamble truncation in compiled briefs (#126).
- `security-review` agent: reusable skill + CLI assessment (#131).
- Codex and Gemini adapter study docs (#174).
- `oracle` extra (`pip install agentfactory-gen[oracle]`) for the oracle's API backend.

### Changed
- README: install the CLI with `uv tool install` or `pipx` (works with PEP 668 "externally managed" Pythons);
  CI smoke-tests `pipx install .` and checks `--version` against `pyproject.toml` (#199).
- **Claude subscription is the default for the completeness oracle**: `skill-completeness-check.py` (v2.1.0),
  `brief --check-completeness`, the preamble oracle and `harness-doctor.sh` run Claude through the Claude Code CLI
  (`claude -p`) with your subscription login or `CLAUDE_CODE_OAUTH_TOKEN`. `ANTHROPIC_API_KEY` is now an optional
  fallback (`--claude-backend api` / `AGENTFACTORY_CLAUDE_BACKEND=api`) and is stripped from the CLI's environment
  so subscription runs are never billed to the API. New `--check-access` flag.
- Oracle models are aliases (`haiku` default, `sonnet`, `opus`) that resolve to the Claude 5 family on the API.
- `settings.local.json.example` no longer puts `ANTHROPIC_API_KEY` in Claude Code's `env`: that setting switches
  Claude Code from the subscription to API billing.
- Gemini adapter follows the 2026 Agent Skills open standard: `.gemini/tools/` → `.gemini/skills/` (#177).
- `--version`, `agent_gen.__version__` and the API's OpenAPI version all read the package version.
- `release.yml` refuses a tag that does not equal `v` + the pyproject version or that has no
  CHANGELOG section, and runs the unit tests with the coverage gate before publishing.
- `pytest` skips `live` tests by default (`addopts = -m 'not live'`); run them with `pytest -m live`.
- `.venv/` is no longer tracked in git (#184); CI pins `ruff>=0.15,<0.16`.
- The Claude adapter's `settings.json` no longer carries keys Claude Code ignores
  (`default_model`, `theme`, …).

### Security
- Wave 2 (#177): executable-content gate on `import` (`--allow-scripts`), `--project-root`
  validation, SHA-256 verification for registry imports, atomic manifest writes.
- Agent and skill names (bundle manifests, `skill-manifest.json`/SKILL.md, CLI arguments) must be a
  single safe path component (`[A-Za-z0-9][A-Za-z0-9._-]{0,63}`, no `..`) and must resolve inside
  their target directory. Previously a crafted name could make `import`/`import-skill` delete or
  overwrite directories outside `.ai/`.
- Registry: `AGENTFACTORY_REGISTRY_URL` and the `zip_url` returned by the registry must be `https://`
  (or `http://localhost`); `file:` and other schemes are refused.
- `import` treats orchestration workflows that declare shell steps as executable content, so they
  go through the same review gate as `scripts/`.
- `.gitignore` now covers orchestrate evidence (`.ai/memory/orchestration-runs/`),
  `.ai/config/user.json` (license key) and `*.json.lock`.
- **Breaking:** `POST /v1/validate` no longer trusts the key prefix (`pro_…`, `enterprise_…` were accepted
  for any suffix). Keys are random (`afk_…`), issued with `agentfactory-api keys add --plan <plan>`,
  stored only as sha256 hashes in a new `license_keys` table, and revocable with
  `agentfactory-api keys revoke <key>`.
- The API refuses to start when `JWT_SECRET` is missing, shorter than 32 characters or a known
  placeholder, unless `AGENTFACTORY_ENV=dev|test` (the dev `docker-compose.yml` sets it). The secret
  is read at call time instead of import time.
- GitHub OAuth: pending `state` values expire after 10 minutes and the store is capped; the
  authorize URL is URL-encoded; a non-200 token exchange returns 502 instead of parsing the body.
- `agentfactory-api` is now a command group: `serve` (default; binds 127.0.0.1, `--dev` for
  auto-reload; previously always `0.0.0.0` with reload) and `keys add|revoke`.
- API tests skip cleanly when the `[api]` extra is not installed.

### Fixed
- Wave 1 (#175): `audit` syncs untracked files before failing, `--version` flag, SKILL.md
  frontmatter parsing on `import-skill`, `import --project-root` conflict check, `wrap --out` discoverability.
- `import --dry-run` prints its preview without first asking to confirm executable scripts (#179).
- `import --from-git` accepts an existing local directory (cloned via `file://`) (#179).
- `migrate` swaps the staged copy in atomically and restores the original if the swap fails;
  before, a failed move after `rmtree` could lose the agent directory.
- Steps run with the project root as working directory, so `orchestrate run --project-root X` runs
  shell and agent steps inside `X` instead of the caller's current directory.
- Contract policies `default_remediation`, `max_retries` and `timeout_seconds` now fill in any step
  field the workflow leaves out (they were never read before).
- `max_retries` counts retries after the first attempt: `remediation: retry` with the default
  `max_retries: 1` now retries once (it retried zero times).
- Nested-run depth (`AGENTFACTORY_ORCH_DEPTH`) is passed to child processes instead of being
  written into the parent's `os.environ`.
- Messages that pointed to non-existent commands or options (`sync`, `retrofit --profile`,
  `agentfactory-gen login`, the old `agent-gen` name).

## [v2.8.0] - 2026-04-22

### Added
- **AgentFactory.md as full master compiled brief**: `agentfactory-gen brief` now upserts
  `<!-- @commands-start/end -->` and `<!-- @rules-start/end -->` sections into
  `.ai/AgentFactory.md`, giving it the same richness as any per-adapter brief (#125)
- **`## Project Context` injected into every adapter brief**: every compiled brief carries
  the human-written preamble from `.ai/AgentFactory.md`, budget-fitted per adapter
  (claude/gemini: 4 000 chars, codex: 2 000 chars with truncation warning) (#125)
- `context_char_limit` per-adapter config key in `_FORMAT_REGISTRY`
- `_collect_project_context()` — extracts preamble before first `<!-- @` marker, strips H1
- `_fit_context_to_budget()` — paragraph-boundary truncation with warning HTML comment;
  adds completeness-check hint when `AGENTFACTORY_LICENSE_KEY` is set
- `.ai/AgentFactory.md` now listed in the Harness Identity Block shared-context section
- `docs/FEATURE-AGENTFACTORY-MD-BRIEF.md` — complete feature doc with workflow diagrams
  and gap analysis

### Fixed
- `docs/WORKFLOWS.md` diagram 1 was architecturally stale since FormatSwitch (#96):
  showed root symlinks pointing to `AgentFactory.md` instead of compiled briefs (#125)
- README described `AgentFactory.md` as "legacy + sync target" — corrected to "master
  compiled brief"

### Tests
- 7 new tests in `test_librarian_lifecycle.py` (203 total): context injection,
  H1/registry stripping, missing-AF.md graceful compile, codex truncation,
  claude no-truncation, AgentFactory.md rules+commands upsert, harness identity reference

---

## [v2.7.0] - 2026-04-22

### Added
- **FastAPI auth backend** (#114): GitHub OAuth flow, JWT httpOnly cookie sessions,
  SQLite default (swappable to PostgreSQL via `DATABASE_URL` env var), license key
  validation endpoint
- `src/agent_gen/api/` — new module: `main.py`, `db.py`, `jwt_utils.py`, `models.py`,
  `deps.py`, `routers/auth.py`, `routers/license.py`
- `agentfactory-api` CLI entry point (uvicorn-backed dev server)
- `api` extras in `pyproject.toml`: `fastapi`, `uvicorn[standard]`, `python-jose`, `httpx`, `pydantic`
- `docker-compose.yml` + `Dockerfile.api` — one-command full-stack local dev (API + PostgreSQL)
- `.env.example` — documents all environment variables
- `api/openapi.json` — committed OpenAPI spec (webapp's authoritative type source)
- `docs/MULTI-REPO-WORKFLOW.md` — two-repo development protocol, type generation, wave map

### Tests
- `src/tests/test_api_auth.py` — 15 tests: JWT, license validation, /auth/me, /auth/logout, /health

---

## [v2.6.0] - 2026-04-22

### Fixed
- `agentfactory-gen init` now creates root symlinks for **all** registered adapters, not
  only the primary one (#120). Previously `init --primary codex` would create `AGENTS.md`
  and `CODEX.md` but leave `CLAUDE.md` and `GEMINI.md` absent.
- `update_harness_files()` now injects `## Available Skills` into files that lack the
  `<!-- @skills-registry:start -->` marker (#121). Previously the injection was silently
  skipped, leaving READMEs without a skills section on first run.

### Tests
- Updated 5 integration stress tests that encoded the old single-adapter root-file behavior
- Added 2 lifecycle tests for skills-registry injection: marker-absent and marker-present

---

## [v2.5.2] - 2026-04-14

### Fixed
- Codex adapter init and `adapter add codex` now default to `model = "gpt-5.4"` instead of the unsupported `o4-mini`
- Compiled Claude, Codex, and Gemini briefs now render actual behavior-rule summaries instead of placeholder version markers
- `diff-visualizer` skill metadata was shortened so Codex can load it without rejecting the `SKILL.md` description field

### Added
- Shared `skill-briefing` rule to keep skill `description` and `triggers` metadata brief-safe for compiled briefs

### Tests
- Added coverage for generated Codex config defaults, Codex brief metadata rendering, and brief-rule propagation across adapters

## [v0.3.1] - 2026-04-13

### Security
- ZIP Slip: replaced `ZipFile.extractall()` with `_safe_extract()` guard in librarian + CLI — blocks path traversal via crafted ZIP entries (S1)
- Prompt injection: all agent names/descriptions sanitized via `_sanitize_for_markdown()` before being written to AI-readable markdown files (S2, S5)
- Path traversal: `_assert_within_root()` rewritten to use `Path.is_relative_to()` — fixes `startswith` prefix-bypass (S3)
- Agent name from URL sanitized with `re.sub(r"[^\w\-]", "-", name)` before use in paths and manifests (S4)
- Dependency versions capped: `click>=8.1,<9.0`, `filelock>=3.13.0,<4.0` (S6)
- `softprops/action-gh-release` pinned to commit SHA (S7)
- `awk` pattern in `release.yml` now escapes `github.ref_name` before use (S8)

### Fixed
- CLI entry point renamed `agent-gen` → `agentfactory-gen` to match the PyPI package name (S0)
- All `agent-gen` references in README and docs updated to `agentfactory-gen`

### Tests
- 78 tests passing, 85% coverage
- Added `test_security.py` with 13 security regression tests
- Added zip-slip tests to `test_librarian_lifecycle.py`
- Added 14 error-path tests to `test_cli.py` (duplicate deploy, uninstall abort, audit, import errors, quiet flag, etc.)

## [v2.5.0] - 2026-04-13

### Added
- **Traceability matrix** — `.ai/memory/milestones.md` living matrix tracking all GitHub issues (open + closed) with branch/PR/commit/tag columns
- **Milestones rule** — `.ai/rules/milestones.md` enforcing matrix maintenance on every PR merge and release
- **git-versioning skill Step 8.5** — mandatory step to update `milestones.md` after every merged PR or release
- **CI pipeline** — `.github/workflows/ci.yml`: ruff lint gate + pytest matrix (Python 3.11 + 3.12) + `--cov-fail-under=80`; branch protection on `dev` requires CI to pass before merge
- **CD pipeline** — `.github/workflows/release.yml`: build wheel/sdist → GitHub Release (notes from CHANGELOG) → PyPI publish via OIDC trusted publishing (no stored secrets)
- **Harness Doctor** — `.ai/scripts/harness-doctor.sh`: full health check script with exit codes 0/1/2 and `--ci` machine-readable mode
- **Global `--quiet`/`-q` flag** — suppresses all informational output across every CLI command (#54)
- **`milestones.md` scaffold on `agent-gen init`** — every new project starts with a traceability matrix (#B)
- **`docs/CICD-WORKFLOW.md`** — full CI/CD concept explainer and pipeline reference

### Fixed
- `git clone` in `--from-git` now passes `--quiet` flag (#53)
- `describe --plan` warns when the given path does not exist on disk (#43)
- Skill version drift audit now emits a warning when `SKILL.md` has no version frontmatter instead of silently skipping (#45)
- Gemini and Codex adapter configs were 0 bytes; now have proper stubs (#41)
- `test-agent` was missing `commands/` and `scripts/` directories (#42)

### Security
- `--from-git` URL validated against allowed schemes (`https://`, `http://`, `git@`, `ssh://`, `git://`) before being passed to subprocess (#58)
- `_assert_within_root()` path traversal guard applied to all filesystem operations on user-supplied paths (#59)

### Enhanced
- `retrofit` warns when multiple CLI profiles are detected for the same repo (#44)
- `CHANGELOG.md` now carries `<!-- version: X.Y.Z -->` marker (#55)
- `repo-state.md` updated to v2.4.2 with full version history (#56)

### Tests
- 14 new tests covering: `init` dir tree + idempotence, `describe --plan`, `wrap --out`, `import-skill --to .`, `import --from-git` (mocked), `_ensure_adapter_wiring`, `_check_repo_state`, skill version drift (#46–#52)

### Infrastructure
- `pyproject.toml` dev extras: added `pytest-cov>=5` and `ruff>=0.4`
- Coverage config: `branch = true`, `fail_under = 80`, `show_missing = true`
- README rewritten with 8 Mermaid workflow diagrams covering every major pipeline

---

## [v2.4.2] - 2026-04-09

### Fixed
- Removed stale `agent_gen.egg-info/` artifact left over from pre-src-layout migration
- Fixed `test-agent` registry description (was "Manual Description")

---

## [v2.4.1] - 2026-04-09

### Changed
- Relocated `tests/` → `src/tests/` to match standard Python src layout
- `pyproject.toml` `testpaths` updated to `["src/tests"]`

---

## [v2.4.0] - 2026-04-09

### Changed
- Moved `agent_gen/` → `src/agent_gen/` (standard Python src layout)
- `pyproject.toml` `packages.find.where = ["src"]`
- Removed stale root-level dirs: `plans/`, `mnt/`, `scripts/`, `issues/`
- Relocated `SPEC.md` → `docs/SPEC.md`
- Updated README with accurate layout diagram, CLI reference, and `docs/SPEC.md` link

---

## [v2.3.2] - 2026-04-09

### Changed
- Renamed single source of truth from `.ai/.CLAUDE.md` → `.ai/AgentFactory.md`
- `CONTEXT_FILE` constant updated; all four root symlinks rewired

---

## [v2.3.1] - 2026-04-09

### Changed
- **git-versioning v1.2.1:** `gh release create` is now mandatory in Step 8 — documented as an atomic step alongside `git tag` and `git push`

---

## [v2.3.0] - 2026-04-09

### Added
- **`agent-gen import --from-git <url>`:** Clone any git repo, auto-retrofit it, extract descriptions from README/CLAUDE.md, generate `skill-manifest.json` stubs, and register — all in one command
- `Librarian._extract_source_context()` — reads source CLAUDE.md and sub-agent markdowns before retrofit to populate intelligent descriptions
- `Librarian._auto_stub_skill_manifests()` — promotes flat sub-agent `.md` files to subdirectories with `skill-manifest.json` stubs

---

## [v2.2.0] - 2026-04-09

### Added
- **git-versioning v1.2.0:** Session Branch Gate (Step 0.5) — blocks all work if on the default branch; guides user to create a feature branch or stash dirty changes

---

## [v2.1.1] - 2026-04-09

### Fixed
- Harness cleanup: removed empty/stub files, fixed stale paths, added missing `skill-manifest.json` files
- Fixed `test-agent/repo-state.md` pointing to wrong repo

### Added
- **Audit gap detection** in `Librarian.audit()`:
  - Gap 1: detect `skill-manifest.json` ↔ `SKILL.md` version drift
  - Gap 2: warn when latest git tag is absent from `repo-state.md`
  - Gap 3: warn when `repo-state.md` remote URL doesn't match `git remote origin`

---

## [v2.1.0] - 2026-04-09

### Added
- `agent-gen init` command — scaffolds full `.ai/` structure, `AgentFactory.md`, root symlinks, adapter wiring
- `Librarian._ensure_adapter_wiring()` — idempotently creates missing adapter symlinks (claude: commands→, skills→; gemini: tools→; codex: prompts→)
- `HARNESS_ROOT` and `CONTEXT_FILE` constants in `librarian.py`

### Changed
- All harness content consolidated under `.ai/` (was scattered at project root)
- `CLAUDE.md`, `AGENTS.md`, `GEMINI.md`, `CODEX.md` all symlink to a single source of truth
- `update_harness_files()` targets simplified to single context file

---

## [v2.0.0] - 2026-04-08

### Added
- **Unified AI Harness:** Symlink-based adapter pattern — Claude, Codex, and Gemini share a single source of truth via `.ai/`
- **Standalone Skill Import:** `agent-gen import-skill <path> --to <agent>`
- **E2E Integration Tests:** `tests/test_cli.py` with `click.testing.CliRunner`
- **Canonical Retrofit Parsing:** Auto-detects and maps Claude Code CLI, Codex CLI, and Gemini CLI folder structures

### Changed
- Librarian `update_harness_files` is symlink-aware — no accidental duplication of root symlinks

### Fixed
- Deeply nested directories no longer crash `shutil.move` during `retrofit`
- Ephemeral harness paths added to `.gitignore`

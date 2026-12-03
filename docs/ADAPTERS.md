# Adapters: serving any AI coding tool from one harness

<!-- version: 1.0.0 -->
Issue: #240 · follow-up for `orchestrate`: #241

AgentFactory is vendor-neutral. You write project context once in `.ai/AgentFactory.md` (plus skills, rules,
commands and agents under `.ai/`). An **adapter** compiles that into the file a given tool reads. The tools a project
serves are your choice, or an agent's: nothing assumes one vendor.

```
            you edit                                  each tool reads its own file
   ┌──────────────────────────┐   agentfactory-gen   ┌───────────────────────────────────────────┐
   │ .ai/AgentFactory.md      │      brief           │ AGENTS.md      Codex, Kimi, OpenCode, …   │
   │ .ai/skills, rules,       │ ───────────────────► │ CLAUDE.md      Claude Code                │
   │ commands, agents         │  one brief per       │ GEMINI.md      Gemini CLI                 │
   └──────────────────────────┘  active adapter      │ QWEN.md        Qwen Code                  │
                                                     │ .cursor/rules/agentfactory.mdc   Cursor   │
                                                     │ .github/copilot-instructions.md  Copilot  │
                                                     │ … any tool you define                     │
                                                     └───────────────────────────────────────────┘
```

## Choose the tools

```bash
agentfactory-gen init                              # default: only AGENTS.md (the vendor-neutral open standard)
agentfactory-gen init --adapters claude,kimi       # exactly these (comma list or repeated flag)
agentfactory-gen init --adapters none              # just .ai/, no instructions file
AGENTFACTORY_ADAPTERS=claude,cursor agentfactory-gen init   # agents/CI: same tools in every new project

agentfactory-gen adapter add cursor copilot        # serve more tools later
agentfactory-gen adapter remove kimi               # stop serving one (your own files and edited configs stay)
agentfactory-gen adapter list                      # active here
agentfactory-gen adapter list --available          # the whole catalogue, with where each entry comes from
agentfactory-gen adapter list --available --json   # for scripts and agents
```

The active list is recorded in `.ai/agent-manifest.json` (`"adapters": [...]`). Projects created before #240 have no
record: their existing `.ai/adapters/*` folders count as active, so nothing changes for them.

## Built-in catalogue

| id | Aliases | Writes | Mode | Notes |
|---|---|---|---|---|
| `agents-md` | `agents`, `generic` | `AGENTS.md` | link | The default. Read by Codex, Kimi Code, OpenCode, Copilot (agent instructions), Cursor, Windsurf, Cline (fallback) |
| `claude` | `claude-code` | `CLAUDE.md`, `.claude/` | link | Skills and commands linked into `.claude/` |
| `codex` | `openai-codex` | `AGENTS.md`, `CODEX.md`, `.codex/` | link | Tighter budgets (10k per skill, 2k context) |
| `gemini` | `gemini-cli` | `GEMINI.md`, `.gemini/` | link | |
| `antigravity` | `agy` | `AGENTS.md`, `.agents/` | link | Skills and rules linked into `.agents/` |
| `kimi` | `kimi-cli`, `kimi-code` | `AGENTS.md` | link | Kimi Code CLI reads AGENTS.md (global: `~/.kimi/AGENTS.md`) |
| `opencode` | | `AGENTS.md` | link | OpenCode reads AGENTS.md (falls back to CLAUDE.md) |
| `qwen` | `qwen-code` | `QWEN.md` | link | |
| `cursor` | | `.cursor/rules/agentfactory.mdc` | copy | Front matter `alwaysApply: true` (Cursor ignores `.md` in `.cursor/rules`) |
| `copilot` | `github-copilot` | `.github/copilot-instructions.md` | copy | A real file, so GitHub.com sees it too |
| `windsurf` | | `.windsurf/rules/agentfactory.md` | copy | Front matter `trigger: always_on`; 6k budgets |
| `cline` | | `.clinerules/agentfactory.md` | copy | |
| `aider` | | `CONVENTIONS.md` + `.aider.conf.yml` | link | `read: CONVENTIONS.md` is written only when `.aider.conf.yml` doesn't exist |

- **link** mode: the file is a symlink to `.ai/adapters/<id>/brief.md`.
- **copy** mode: the file is written, for tools and hosts that don't follow links. A copy carries the
  `<!-- @compiled-by: agentfactory-gen -->` marker. Only marked files are refreshed or removed. A file you wrote
  yourself (or a symlink to your own file) is never touched: it's reported as `[skip] … not clobbered`.

Each tool's convention was checked against its vendor's docs when it was added. If a vendor changes it, override the
entry (next section) without waiting for a release.

## Shared files (AGENTS.md)

Several tools read `AGENTS.md`, so one active adapter **owns** it:
- **Recompiling** (`agentfactory-gen brief`): the owner is the adapter the existing link points to, if that adapter
  is still active and reads the file; otherwise the first active one in catalogue order (`agents-md` first).
- **Adding:** `adapter add codex` hands `AGENTS.md` to Codex's brief (`[linked] AGENTS.md -> … (now served by
  'codex')`). Later `brief` runs keep that.
- **Removing:** removing the owner hands the file to the next reader. Removing the last reader removes the file.

## Add your own tool (no release needed)

Put entries in `.ai/config/adapters.json` (this project) or `~/.agentfactory/adapters.json` (all your projects).
Later files override earlier ones by `id`, so you can also change a built-in.

```json
{
  "adapters": {
    "acme": {
      "label": "ACME Coder",
      "instructions": [".acme/RULES.md"],
      "link_mode": "copy",
      "front_matter": "---\nalways: true\n---\n",
      "context_char_limit": 3000
    }
  }
}
```

```bash
agentfactory-gen adapter list --available     # … acme  .acme/RULES.md  ACME Coder [project]
agentfactory-gen adapter add acme             # writes .acme/RULES.md from .ai/AgentFactory.md
```

| Field | Meaning | Default |
|---|---|---|
| `instructions` (or `root_files`) | file(s) the tool reads, relative to the project root; nested paths are fine | required |
| `label`, `aliases` | shown in `adapter list`; other names accepted by `--adapters` | `""`, `[]` |
| `link_mode` | `symlink` or `copy` | `symlink` |
| `front_matter` | text put before the brief (rule headers some tools need) | `""` |
| `folder_symlink` | a settings folder linked to `.ai/adapters/<id>/` (e.g. `.claude`) | none |
| `wiring` | links inside `.ai/adapters/<id>/` (e.g. `{"skills": "../../skills"}`) | `{}` |
| `config_file`, `config_default` | a config created once in `.ai/adapters/<id>/` | none |
| `root_config` | `{"path": …, "default": …}`: a config created once at the project root | none |
| `header`, `sections`, `section_order` | the brief's title and which sections it has (skills, commands, agents, rules) | generic |
| `skill_char_limit`, `context_char_limit`, `completeness_threshold` | budgets and the completeness gate | 18000, 4000, 90 |

A bad file is a one-line error naming it (`adapters.json: not valid JSON …`).

## Running these tools from workflows

This page covers instruction files. Running steps with these CLIs in `agentfactory-gen orchestrate` works today
through `.ai/config/orchestration.json` (any command line); built-in presets for the catalogued CLIs are #241.

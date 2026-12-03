# Design: `af summon` — create, equip and launch a project agent in one command

<!-- version: 0.1.0 -->
Status: **draft, needs design review** (label `needs-design-review`). Nothing here is implemented.
Issues: #244 (this command) · #243 (plugin sources) · #240 (vendor-neutral adapters) · #241 (orchestrate presets) ·
agentfactory-harness#33 (`/summon` in the TUI).

## 1. In one paragraph

You are in a project and want an agent that reviews code, with the review skills you keep in your own plugin
repository, running on Claude Opus. Today that means: `init`, `deploy`, copy the skills by hand, `adapter add`,
remember the CLI flags, start the CLI and explain who it should be. `af summon` does all of it:

```bash
af summon reviewer-agent --model claude-opus \
    --add-plugin review-kit https://github.com/<you>/my-plugins.git
```

The agent is created **in this project** (`.ai/agents/reviewer-agent/`), equipped with that plugin, wired for the
project's AI tools, and a session opens with the chosen model already acting as that agent. Next time,
`af summon reviewer-agent` just opens it again. `af` is a short alias of `agentfactory-gen` (`ag` was avoided: it is
The Silver Searcher's command on many systems).

## 2. Concepts

| Term | Meaning |
|---|---|
| **Agent** | A folder `.ai/agents/<name>/` with the 5 standard folders (skills, commands, docs, scripts, orchestration) and an `agent-manifest.json`. Portable: `wrap` makes it a ZIP. |
| **Plugin** | A folder you maintain: `plugin.json` (neutral) and/or `.claude-plugin/plugin.json`, `.codex-plugin/plugin.json`, plus `skills/<n>/SKILL.md`, `commands/*.md`, `scripts/`. |
| **Plugin source** | Where a plugin comes from: a git URL, a local path, or a **marketplace** (a repo with `.claude-plugin/marketplace.json` or `.agents/plugins/marketplace.json` listing several plugins). |
| **Model → tool** | `--model claude-opus` picks the **tool** (an adapter, #240: Claude Code) and the **model flag** that tool takes (`--model opus`). |
| **Summon** | Make sure the agent exists and is equipped (idempotent), then launch the tool as that agent. |

## 3. What `af summon` does

```text
 af summon reviewer-agent --model claude-opus --add-plugin review-kit <source>
   │
   ├─1─ project?  .ai/ here (or --project-root)? ── no ──► error naming nearby projects (#239)
   │                                                        (or create it with --init)
   ├─2─ model     "claude-opus" ──► tool: claude   launch: claude --model opus
   │              adapter "claude" active? ── no ──► adapter add claude            (#240)
   │
   ├─3─ plugins   for each --add-plugin NAME SOURCE:
   │              fetch SOURCE ──► ~/.agentfactory/plugins/<source-id>@<commit>/   (cache, pinned)
   │              marketplace? ── yes ──► pick plugin NAME from marketplace.json
   │              read plugin.json (+ .claude-plugin / .codex-plugin)
   │
   ├─4─ safety    import gate on scripts/ and hooks (CRAFT ADR 0007) ── executable? ──► ask
   │              --require-signature? ──► verify the plugin's .sig (Appendix D)
   │
   ├─5─ agent     .ai/agents/reviewer-agent/   create or update
   │              skills/  commands/  docs/  scripts/  orchestration/   ◄── from the plugin(s)
   │              agent-manifest.json: model, plugins: [{name, source, commit}]
   │
   ├─6─ wire      recompile briefs (AGENTS.md, CLAUDE.md, …) ── the agent shows up in every tool
   │              link the agent's skills/commands where the tool looks (.claude/skills/…)
   │
   └─7─ launch    claude --model opus \
                    --plugin-dir ~/.agentfactory/plugins/<source-id>@<commit>/review-kit \
                    --append-system-prompt "You are reviewer-agent. Read .ai/agents/…"
                  (--no-launch: stop here; --json: print all of the above as JSON)
```

Every step is idempotent: running the same command again changes nothing and only launches.

## 4. The project before and after

```text
 before                                    after  af summon reviewer-agent --model claude-opus
                                                  --add-plugin review-kit <source>
 my-app/                                   my-app/
 ├── .ai/                                  ├── .ai/
 │   ├── AgentFactory.md                   │   ├── AgentFactory.md        (lists reviewer-agent)
 │   ├── agent-manifest.json               │   ├── agent-manifest.json    (+ adapter claude)
 │   └── adapters/agents-md/               │   ├── adapters/agents-md/  adapters/claude/
 ├── AGENTS.md                             │   └── agents/reviewer-agent/
 └── src/                                  │       ├── agent-manifest.json  model + plugins (pinned)
                                           │       ├── skills/review-pr/SKILL.md      ◄─ review-kit
                                           │       ├── commands/review.md             ◄─ review-kit
                                           │       ├── scripts/diff-stats.sh  ◄─ review-kit (gated)
                                           │       └── docs/  orchestration/
                                           ├── AGENTS.md   CLAUDE.md   .claude/
                                           └── src/

 outside the project, shared by all projects:
 ~/.agentfactory/plugins/github.com-you-my-plugins@3f2a91c/review-kit/   (read-only cache)
```

## 5. Resolving `--model`

```text
 --model value          tool (adapter)      launch                                   notes
 ─────────────────────  ──────────────────  ───────────────────────────────────────  ─────────────
 claude-opus            claude              claude --model opus                      alias
 claude-sonnet          claude              claude --model sonnet
 claude:claude-opus-5-5 claude              claude --model claude-opus-5-5           exact id
 codex-gpt-5            codex               codex -m gpt-5
 gemini-2.5-pro         gemini              gemini -m gemini-2.5-pro                 verify flag
 kimi-…  qwen-…  …      kimi / qwen / …     from the catalogue entry's launch block  verify per tool
 --tool claude --model opus                 same as claude-opus                      explicit form
 (none)                 the agent's saved model, else the project's first active tool
```

Each adapter catalogue entry (#240) gets a `launch` block, e.g.
`{"command": ["claude"], "model_flag": "--model", "aliases": {"opus": "opus"}, "plugin_flag": "--plugin-dir",
"prompt_flag": "--append-system-prompt"}`. Tools without a plugin flag get the agent's skills through `.ai/` links
and the brief instead. Every launch block is checked against the vendor's docs before it ships; users override it in
`.ai/config/adapters.json` like any catalogue field.

## 6. Resolving a plugin source

```text
 --add-plugin NAME SOURCE
               │
     SOURCE is │ a git URL ──► clone --depth 1 (or --ref) into the cache; record the commit
               │ a path    ──► read in place (not cached); record the path + its git commit
               ▼
     marketplace.json at the root?  (.claude-plugin/ or .agents/plugins/)
        ├── yes ──► NAME must be one of its plugins ──► that plugin's folder
        └── no  ──► SOURCE is the plugin itself; NAME must equal its plugin.json "name"
```

Mapping a plugin onto the agent's folders:

| Plugin has | Agent gets | Note |
|---|---|---|
| `skills/<n>/SKILL.md` (+ files) | `skills/<n>/` | the main payload |
| `commands/*.md` | `commands/` | slash commands / prompts |
| `scripts/*` | `scripts/` | listed by the import gate |
| `docs/*` | `docs/` | |
| `hooks/`, MCP servers | listed, not installed (open question 1) | they run code automatically |
| `.claude-plugin/`, `.codex-plugin/` | used at launch (`--plugin-dir`), not copied | vendor wiring stays the plugin's |
| `tests/` | not copied | |

## 7. Example workflows

### 7.1 First summon in a fresh project

```text
$ cd ~/code/my-app && af init
$ af summon reviewer-agent --model claude-opus \
      --add-plugin review-kit https://github.com/<you>/my-plugins.git
[summon] model claude-opus → tool claude (Claude Code), launch: claude --model opus
[summon] adapter 'claude' added (CLAUDE.md, .claude/)
[summon] fetching my-plugins … 3f2a91c  (marketplace: 2 plugins; using review-kit 0.3.0)
[gate]   review-kit ships 1 executable file: scripts/diff-stats.sh
         Proceed? [y/N]: y
[summon] agent reviewer-agent created: 1 skill, 1 command, 1 script, from review-kit@3f2a91c
[summon] briefs recompiled (AGENTS.md, CLAUDE.md)
[summon] launching: claude --model opus --plugin-dir ~/.agentfactory/plugins/…/review-kit …
  (Claude Code opens; first line: "I'm reviewer-agent. Skills: review-pr. Ready.")
```

### 7.2 Summon again: just launch

```text
$ af summon reviewer-agent
[summon] reviewer-agent: up to date (review-kit@3f2a91c, model claude-opus)
[summon] launching: claude --model opus …
```

### 7.3 Add a second plugin to the agent

```text
$ af summon reviewer-agent --add-plugin security-kit ~/plugins/security-kit --no-launch
[summon] security-kit (local path, commit 91be0d2): 2 skills → reviewer-agent
[summon] reviewer-agent: review-kit@3f2a91c, security-kit@91be0d2
$ af plugin list --agent reviewer-agent
  review-kit    0.3.0  github.com/<you>/my-plugins@3f2a91c
  security-kit  0.1.0  ~/plugins/security-kit@91be0d2
$ af plugin update reviewer-agent review-kit     # moves the pin to the source's newest commit
```

### 7.4 Same agent, another tool

```text
$ af summon reviewer-agent --model codex-gpt-5
[summon] adapter 'codex' added (CODEX.md, .codex/); AGENTS.md now served by codex
[summon] launching: codex -m gpt-5 "<you are reviewer-agent …>"
```

The agent is shared: both tools see the same skills; the manifest keeps the last model used as the default.

### 7.5 An agent summons an agent (no prompts, machine-readable)

```text
$ af summon test-writer --model claude-sonnet --add-plugin tdd-kit <source> --no-launch --json --yes
{"agent": "test-writer", "project": "/home/you/code/my-app", "tool": "claude", "model": "sonnet",
 "plugins": [{"name": "tdd-kit", "source": "<source>", "commit": "77c0e1a"}],
 "gated": ["scripts/run-tests.sh"],
 "launch": ["claude", "--model", "sonnet", "--plugin-dir", "…/tdd-kit",
            "--append-system-prompt", "…"]}
```

`--yes` accepts the import gate; without it, a gated plugin makes `--no-launch --json` exit 1 with the list, so a
calling agent can show it to a human first.

### 7.6 From the harness TUI (agentfactory-harness#33)

```text
 factory TUI                         af (AgentFactory)                       TUI session
 ───────────                         ─────────────────                       ───────────
 /summon reviewer-agent  ─────────►  af summon reviewer-agent … --no-launch
   --model claude-opus                 --json        (steps 1–6)
   --add-plugin …        ◄─────────  {agent, model, skills, brief, …}
                         ──────────────────────────────────────────► new tab "reviewer-agent"
                                                                     system prompt = brief + skills
                                                                     model = Opus via the SDK
```

### 7.7 Team / CI: reproducible and verified

```text
$ af summon reviewer-agent --model claude-opus \
      --add-plugin review-kit https://github.com/<team>/plugins.git@v0.3.0 \
      --require-signature --signer <team-signer> --no-launch
$ af wrap reviewer-agent --sign ~/.ssh/team_key && af publish reviewer-agent
  (the unit records review-kit@<commit>; teammates: af import --from-registry reviewer-agent)
```

## 8. Command reference (proposed)

```text
af summon <agent> [--model M | --tool T --model M] [--add-plugin NAME SOURCE]...
                  [--init] [--no-launch] [--json] [--yes] [--require-signature [--signer S]]
                  [--project-root P]
af plugin list [--agent A] [--available]       plugins on an agent / in registered sources
af plugin update <agent> [<plugin>]            move pins to the newest commit (re-gates scripts)
af plugin remove <agent> <plugin>              remove what that plugin brought (keeps your edits)
af summon --list [--json]                      agents in this project, with model and plugins
af                                             = agentfactory-gen (installed alongside it)
```

## 9. Safety

- **Nothing is fetched without an explicit source** on the command line or in the agent's manifest.
- **Pinned:** every plugin is recorded with its commit; `plugin update` is the only thing that moves it.
- **Gated:** scripts and other executables pass the import gate (ADR 0007) before they land in the project;
  `--yes` is explicit; hooks and MCP servers are listed, not installed (open question 1).
- **Verified when asked:** `--require-signature` uses the same SSH signatures as `import --require-signature`
- **Contained:** writes stay inside the project, except the read-only plugin cache in `~/.agentfactory/plugins/`.
- **Names** of agents and plugins are validated like today's agent names (no `..`, no paths).

## 10. How it fits with the other work

```text
 #240 adapters (in review, #242) ──► model → tool, wiring, briefs
 #243 plugin sources + deploy --plugins ──► fetch, pin, map plugin → agent folders
 #244 af summon ──► the one command on top of both, + launch
 #241 orchestrate presets ──► a summoned agent as a workflow step  {"agent": "reviewer-agent", …}
 harness#33 /summon ──► the TUI wrapper
```

Suggested order: #242 merge → #243 (plugin sources) → #244 (summon) → harness#33 → #241.

## 11. Open questions for your review

1. **Hooks and MCP servers** in a plugin: only list them (proposed), or install them with a second confirmation?
2. **Vendor plugin systems:** launch with the tool's own plugin flag when it has one (`claude --plugin-dir`,
   proposed), or always copy into `.ai/agents/<name>/`? (Both happen in this design: copied for every tool, loaded
   natively where possible.)
3. **Auto-init:** refuse outside a project unless `--init` (proposed), or initialise silently?
4. **Cache location:** `~/.agentfactory/plugins/` (proposed) or inside the project (`.ai/cache/`, more
   reproducible, bigger repos)?
5. **Model aliases:** short names like `claude-opus` maintained in the catalogue (proposed), or only exact model ids?
6. **The first message:** inject "You are <agent>" via the tool's system-prompt flag (proposed) or as the first user
   message (works with every tool, but shows up in the transcript)?
7. **Name:** `af` as an extra console script of the same package (proposed), or a shell alias suggested in docs only?

# Reference Repos Rules
<!-- version: 1.0.0 -->
- **Before every plan:** read every `.refs/*/index.yml` (`for f in .refs/*/index.yml; do cat "$f"; done`); cite `<repo>/<path>:<line>` for every borrowed idea; never copy reference code into `src/`.
- **What `.refs` is:** a gitignored link to a central folder of reference repos shared by several projects on the
  machine (e.g. `.refs` → `../../sources`). Each repo has an `index.yml` describing every subfolder. Never commit
  `.refs`, never treat a reference as a dependency, never write absolute `.refs` paths in docs.
- **Plugins (#243, #244):** plugin and `af summon` work must check the Agent Plugins references first —
  `agent-plugins-spec` (normative `plugin.json`, skills, MCP, hooks schemas), `agent-plugins-conformance` (what clients
  must support) and `agent-plugins-example` (canonical package, migration from `.claude-plugin`/`.codex-plugin`).
- **Adding a reference:** clone it once into the central folder (`git clone <url> .refs/<name>`), write its
  `index.yml`, and add it to the owner's central list of references. No change to this rule is needed.
- **No `.refs` on this machine?** Skip the reading step; nothing in the build or tests depends on it.

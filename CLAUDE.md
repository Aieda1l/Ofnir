@AGENTS.md

## Claude Code Harness Conventions

- **Subagent Role Mapping:** Delegate bounded work to fresh `Agent` tool subagents following the Delegation Contract in `AGENTS.md`:
  - `explorer`: `Explore` or `ecc:code-explorer` (read-only codebase discovery)
  - `researcher`: `general-purpose` with read-only constraint (live API, library, and architecture research)
  - `planner`: `Plan` or `ecc:planner` using `superpowers:writing-plans` (writes plans to `docs/plans/active/`; no production code)
  - `implementer`: `general-purpose` scoped to one bounded task using TDD (`superpowers:test-driven-development`)
  - `reviewer`: fresh read-only specialist (`ecc:code-reviewer`, `ecc:python-reviewer`, `ecc:fastapi-reviewer`, `ecc:react-reviewer`, `ecc:typescript-reviewer`, `ecc:security-reviewer`) — use separate instances for the Spec pass and Quality pass
  - `ui-reviewer`: fresh `ecc:a11y-architect` or read-only `general-purpose` auditing against `docs/DESIGN_BRIEF.md`, design tokens, and Playwright screenshots
  - `verifier`: fresh `general-purpose` or `ecc:e2e-runner` executing `docs/TEST_PLAN.md` gates (fixes nothing unless reassigned as `implementer`)
- **Installed Workflow & UI Skills:** Invoke installed skills directly when relevant — `superpowers:brainstorming`, `superpowers:writing-plans`, `superpowers:test-driven-development`, `superpowers:systematic-debugging`, `superpowers:verification-before-completion`, `ui-ux-pro-max`, `dataviz`, `ecc:design-system`, `ecc:frontend-design-direction`, and `21st-ui-review`.
- **Local Environment:** Windows 11 workstation using Git Bash (`bash`), Python 3.13 + `uv`, Node 22 + `pnpm`. Prefer dedicated tools (`Read`, `Edit`, `Write`, `Glob`, `Grep`) over shell equivalents and use Unix forward-slash paths in `Bash` commands.
- **Git & Secret Safety:** Never commit or push unless explicitly asked. Never commit `.env`, API keys, or local cache databases.

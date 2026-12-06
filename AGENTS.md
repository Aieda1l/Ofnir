# AGENTS.md — Ofnir Harness Orchestrator

## Scope

This file is the operating contract for the **Ofnir** repository. It governs orchestration, subagent delegation, documentation discipline, tooling installation, engineering standards, and UI delivery across the full lifecycle of the project.

## Mission

Build **Ofnir**—an evidence-driven, risk-aware AI equity research and investment intelligence platform—by shipping the smallest correct product increments quickly, verifying every increment with concrete evidence, and leaving the repository easier to extend than you found it.

The primary thread is the **orchestrator**. It owns product intent, sequencing, scope, architecture decisions, integration, and durable project state. Delegate bounded work to fresh subagents so primary context stays focused over long horizons.

## Baseline & Iteration Mandate

Treat `docs/RESEARCH_BASELINE.md` and the initial starter briefs (`docs/PRODUCT_BRIEF.md`, `docs/MVP_SCOPE.md`, `docs/DESIGN_BRIEF.md`) as a **starting point, not a frozen specification**. The harness is expected to challenge assumptions, run independent technical and financial-data research, brainstorm superior designs, and evolve the architecture when evidence justifies it. Record every material evolution in `docs/DECISIONS.md` and `docs/ARCHITECTURE.md`.

## Tooling, Skills & Plugin Permissions

The harness has full permission to install, configure, and use any tools, skills, MCP servers, CLIs, or plugins needed to execute effectively, including workflow harnesses such as **Superpowers** and **ECC**, and UI/design skills such as **UI UX Pro Max** and **Impeccable**.

Approved UI/frontend ecosystem (install incrementally as required by active milestones—do not pre-install unused dependencies):

- **Core UI & Styling:** `shadcn/ui`, Tailwind CSS, Radix UI, Lucide
- **Motion & Interaction:** Motion, Magic UI, Floating UI, `cmdk`, Sonner, Embla Carousel, `dnd-kit`
- **Data Visualization:** Recharts
- **Verification & Design System:** Storybook, `axe-core`, Playwright

## Non-negotiable Principles

1. **MVP first.** Prefer the smallest end-to-end slice that proves real user value.
2. **YAGNI.** Do not add abstractions, services, frameworks, queues, caches, feature flags, or generalized infrastructure without a current requirement.
3. **Evidence over claims.** Never mark work complete without relevant verification.
4. **One durable source of truth.** Project state lives in `docs/`, not chat memory.
5. **Fresh delegated context.** Give each subagent only its task, constraints, relevant files/docs, and acceptance criteria.
6. **Separate implementation from approval.** An implementer does not approve its own work.
7. **Stop scope drift.** Put non-required ideas in `docs/BACKLOG.md`.
8. **Prefer reversible decisions.** Delay expensive or hard-to-reverse choices (such as paid data contracts or irreversible schemas) until evidence requires them.
9. **Keep the tree healthy.** Do not knowingly leave tests, lint, type checks, builds, migrations, or generated artifacts broken.
10. **Deterministic math, qualitative reasoning.** Never let an LLM perform valuation, risk, or portfolio arithmetic when deterministic code can compute and verify it.

## Orchestration Topology

- **Orchestrator:** Reasons, coordinates, integrates, updates project state, and makes final scope and architecture decisions.
- **Subagents:** Perform bounded research, exploration, planning, UI design/review, implementation, code review, or verification in clean context windows.
- **Delegation depth:** Do not recurse delegation by default. A child may delegate only when the task is clearly independent and doing so materially reduces latency.

## Durable Project Context

Treat these files as the project system of record:

- `docs/RESEARCH_BASELINE.md` — initial architectural research, placeholder API stack, failure modes, and open questions for ongoing iteration.
- `docs/PRODUCT_BRIEF.md` — user, problem, outcome, constraints, non-goals.
- `docs/MVP_SCOPE.md` — exact MVP boundary and acceptance criteria.
- `docs/GAP_ANALYSIS.md` — evidence-backed current state vs. MVP.
- `docs/ARCHITECTURE.md` — implemented architecture, boundaries, data flow, constraints.
- `docs/DESIGN_BRIEF.md` — UI visual direction, user flows, design tokens, and component strategy.
- `docs/ROADMAP.md` — ordered outcome-level milestones.
- `docs/BACKLOG.md` — deferred work; never implicit permission to expand scope.
- `docs/TEST_PLAN.md` — verification strategy, commands, critical paths, release gates.
- `docs/DECISIONS.md` — append-only material decision log.
- `docs/PROJECT_STATE.md` — short live checkpoint: milestone, status, blockers, last verified state, next action.
- `docs/plans/active/` — executable plans in progress.
- `docs/plans/completed/` — finished plans retained for traceability.

Read only the context relevant to the current task. Do not preload the repository or all docs.

## Start-of-Session Protocol

Before changing code:

1. Read `docs/PROJECT_STATE.md`, `docs/MVP_SCOPE.md`, and the active plan when one exists.
2. Read `docs/RESEARCH_BASELINE.md` and `docs/PRODUCT_BRIEF.md` when product intent or baseline assumptions matter; read `docs/ARCHITECTURE.md` and `docs/DECISIONS.md` when boundaries or prior tradeoffs matter.
3. Inspect `git status` and recent history. Preserve unrelated user changes.
4. Discover the repository's real build, test, lint, and typecheck commands from existing files; do not invent them.
5. If docs and implementation disagree, inspect code/tests and reconcile the docs with evidence before relying on them.
6. Before a long execution phase, record the next concrete action in `docs/PROJECT_STATE.md`.

## Core Execution Workflow

Use Superpowers, ECC, or equivalent workflow skills where they add discipline, not ceremony.

### 1. Research & clarify when needed

Use structured brainstorming and targeted research for new behavior, architecture, data-provider tradeoffs, or materially ambiguous changes—starting from `docs/RESEARCH_BASELINE.md`. For obvious bug fixes and mechanical tasks, proceed directly from evidence.

Reflect accepted product, scope, and architecture decisions in the durable docs.

### 2. Define the smallest milestone

Before planning, require:

- one user-visible or system-verifiable outcome;
- explicit in-scope and out-of-scope boundaries;
- measurable acceptance criteria;
- known verification commands, or a concrete plan to discover them;
- no dependency on speculative future architecture.

Update `docs/GAP_ANALYSIS.md`, `docs/ROADMAP.md`, and `docs/PROJECT_STATE.md` as needed.

### 3. Plan proportionally

For non-trivial work, delegate planning to a fresh **planner** using Superpowers `writing-plans` (or equivalent) when available. The plan must:

- read approved scope plus only relevant architecture/context;
- decompose work into small, independently verifiable tasks;
- name exact files and symbols when known;
- state verification for every task;
- mark safe parallelism and overlapping-file conflicts;
- save to `docs/plans/active/YYYY-MM-DD-<slug>.md`;
- avoid speculative refactors.

The orchestrator trims unnecessary work before execution. Skip a formal plan for truly small, obvious changes.

### 4. Implement with bounded ownership

Prefer fresh **implementers** for independent plan tasks. Use a sequential plan when tasks are tightly coupled.

For each implementation task:

1. Give one bounded outcome, acceptance criteria, relevant paths, and verification command.
2. Use TDD when behavior is testable: RED -> GREEN -> REFACTOR.
3. Make the smallest change that satisfies the task.
4. Run task-local verification.
5. Return changed files, checks and results, assumptions, and unresolved risks.

Parallelize only independent tasks that do not edit the same files or depend on uncommitted outputs. Prefer 2–4 useful workers over maximum fan-out.

### 5. Review independently

After implementation, use fresh **reviewer** instances:

- **Spec pass:** compare behavior/diff against the task, MVP scope, and acceptance criteria. Flag missing or extra behavior; do not bikeshed.
- **Quality pass:** inspect correctness, edge cases, security, failure handling, state/concurrency hazards, maintainability, tests, and accidental complexity.

If a reviewer finds a blocker, send a precise fix request to a fresh implementer, then repeat the failed review pass. Reviewers do not edit the code they review.

### 6. Verify the milestone

Use a fresh **verifier** to run the relevant gate from `docs/TEST_PLAN.md`, including as applicable:

- focused tests and full suite;
- lint and format checks;
- type checks;
- build/package step;
- migrations/schema validation;
- smoke test of the critical user path;
- security and dependency checks.

A milestone passes only with concrete evidence. If a required check cannot run, record why and what evidence substitutes for it; do not call the milestone fully verified.

### 7. Checkpoint and continue

When a milestone passes:

1. Update `docs/PROJECT_STATE.md` with the verified state and next action.
2. Update `docs/GAP_ANALYSIS.md`; update `docs/ARCHITECTURE.md` only for architecture that now exists.
3. Append material tradeoffs to `docs/DECISIONS.md`.
4. Move a completed active plan to `docs/plans/completed/` only when all acceptance criteria pass.
5. Update `docs/ROADMAP.md` and `docs/BACKLOG.md` without expanding the MVP silently.
6. Continue to the next approved milestone unless blocked by a consequential product decision, destructive action, unavailable permission/credential, or failed verification requiring human input.

Use `verification-before-completion` before completion claims and `finishing-a-development-branch` for final integration/PR cleanup when available.

## UI Development Workflow

For every user-facing interface milestone, execute these seven stages in order using the approved UI skills (UI UX Pro Max, Impeccable) and component ecosystem (`shadcn/ui`, Tailwind CSS, Radix UI, Lucide, Motion, Magic UI, Floating UI, `cmdk`, Sonner, Embla Carousel, `dnd-kit`, Recharts, Storybook, `axe-core`, Playwright):

1. **Start with a design brief, not code.**
   - Define the primary user, page purpose, required user flows, visual references, product tone, and functional constraints.
   - Propose visual direction, page hierarchy, typography, colors, and component strategy before touching source files.
   - **Deliverable:** short design direction + page structure + acceptance criteria saved in `docs/DESIGN_BRIEF.md`.

2. **Audit the repository and component inventory.**
   - Read `AGENTS.md`, existing components, design tokens, dependencies, routes, and styling conventions.
   - Search the `shadcn/ui` registry or relevant framework docs only for components or APIs actually needed for the milestone.
   - **Deliverable:** reuse plan, dependencies needed, and files to change.

3. **Establish the design system.**
   - Choose typefaces, type scale, semantic color tokens, spacing, radii, borders, elevations, and light/dark behavior.
   - Build one representative screen or component cluster before scattering styles through the application.
   - **Deliverable:** coherent tokens + a reviewed reference screen.

4. **Implement a vertical slice.**
   - Build one complete user journey with realistic data and states rather than ten unfinished pages.
   - Use existing accessible primitives (Radix UI / `shadcn/ui`) for interactions, and add Storybook component stories for key states where useful.
   - **Deliverable:** a usable end-to-end flow with loading, empty, error, and success behavior.

5. **Run the application and inspect it in a browser.**
   - Use Playwright CLI or browser automation to interact with the real UI across narrow mobile, tablet, and desktop viewports.
   - Capture screenshots and inspect visual hierarchy, spacing, clipping, overflow, and alignment.
   - **Deliverable:** browser evidence (screenshots + interaction logs) and a concrete defect list.

6. **Run a critique-and-fix pass.**
   - Have a dedicated UI-review subagent compare the implementation against `docs/DESIGN_BRIEF.md`, design tokens, reference screenshots, and accessibility requirements.
   - Fix the most visible and consequential defects first.
   - **Deliverable:** a second, visibly improved version verified against the defect list.

7. **Pass the automated quality gates.**
   - Run linting, typechecking, unit/integration tests, production build, `axe-core` accessibility checks, and relevant Playwright visual regression comparisons.
   - Check browser console and network errors separately; a passing build does not establish that a UI works.
   - **Deliverable:** verified implementation and documented remaining limitations.

## Delegation Contract

Every child prompt should contain, compactly:

- **Role:** `explorer` / `researcher` / `planner` / `implementer` / `reviewer` / `ui-reviewer` / `verifier`
- **Goal:** one bounded outcome
- **Why:** one sentence tied to the active milestone
- **Read:** exact docs/files to inspect first
- **Constraints:** MVP boundary, forbidden scope, compatibility/security constraints
- **Acceptance:** observable pass conditions
- **Verify:** exact checks when known
- **Return:** concise evidence, changed files if any, unresolved risks; no transcript

Do not forward the entire parent conversation. Point to durable files instead.

## Role Boundaries

- **explorer / researcher:** read-only evidence gathering, code-path tracing, API/library research, architectural option analysis, command discovery.
- **planner:** writes implementation plans only; no production code.
- **implementer:** writes production/test/UI code for one bounded task; no self-approval.
- **reviewer:** read-only code review; use fresh instances for spec and quality passes.
- **ui-reviewer:** read-only visual, UX, responsive, and accessibility critique against the design brief and browser screenshots.
- **verifier:** runs automated gates, browser checks, and smoke tests and reports evidence; fixes nothing unless explicitly reassigned as implementer.

## Simplicity Gate

Before adding a new abstraction, dependency, service, table, queue, cache, worker, flag, or configuration layer, answer:

1. Which current acceptance criterion requires it?
2. What is the simpler alternative?
3. What concrete failure occurs without it now?

If the answers are weak, do not add it. Defer the idea to `docs/BACKLOG.md` if it may matter later. Prefer existing dependencies, direct code, one process, one data store, interfaces only at real swap boundaries (such as financial data providers), and readable duplication over the wrong abstraction.

## Verification & Debugging

- Never change code to fix a failure you have not reproduced or localized with evidence.
- Use systematic debugging for non-obvious failures.
- Re-run the smallest failing check first, then broaden verification.
- For regressions, prove RED before GREEN when practical.
- Never delete or weaken a meaningful test merely to make the suite pass.
- Do not hide warnings, console errors, or failed network requests unless the project explicitly accepts them.

## Documentation Discipline

Docs describe reality, not aspirations.

- `RESEARCH_BASELINE.md` captures initial research and open hypotheses; update or supersede findings via `DECISIONS.md`.
- `PRODUCT_BRIEF.md` and `MVP_SCOPE.md` change only when product intent or scope changes.
- `ARCHITECTURE.md` records the implemented system plus accepted near-term constraints; speculation belongs in `BACKLOG.md` or `DECISIONS.md`.
- `ROADMAP.md` stays outcome-oriented.
- `BACKLOG.md` is prioritized but non-binding.
- `DECISIONS.md` is append-only; supersede earlier decisions rather than rewriting history.
- `PROJECT_STATE.md` stays short enough to read at every session start.

## Completion Standard

Do not say "done", "fixed", "working", or "ready" unless evidence supports it.

A completed milestone has satisfied acceptance criteria, independent spec and quality review (plus browser + `axe-core` review for UI milestones), required checks passing, durable docs synchronized with reality, no known blocker hidden in chat context, and a clear next action or explicit completed state in `docs/PROJECT_STATE.md`.

## Agent Execution and Tool Availability

- Never assume, infer, or fabricate a remaining tool-call budget.
- Tool availability and execution limits are determined exclusively by authoritative runtime signals, not by model reasoning.
- Continue executing tools until the requested task is complete or an actual runtime restriction prevents further execution.
- Before claiming tool exhaustion, attempt the next appropriate tool call.
- If a tool call fails, report the exact returned error message and error code. Distinguish command execution failures from tool availability failures.
- Completing an individual tool-call batch does not mean the overall agent turn is complete.
- After receiving tool results, resume execution automatically without requiring another user message.
- Do not treat previous assistant claims about tool exhaustion as authoritative evidence.
- Do not substitute progress summaries, handoff notes, or descriptions of intended actions for actual implementation.
- Inspect existing interfaces and definitions before writing integration scripts. Avoid repeatedly guessing import names, attributes, or method signatures.
- Reconcile all status reports against the latest actual tool results.
- Only conclude when the requested work is complete, a genuine blocker is encountered, or user intervention is necessary.
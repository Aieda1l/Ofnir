# Ofnir

**Ofnir** is a personal, local-first AI equity research and investment intelligence platform built for medium-term (3–12 months) and long-term (1–10 years) investing.

Instead of relying on ad-hoc prompts or bloated multi-persona chat loops, Ofnir separates **deterministic financial math**, **point-in-time data caching**, **grounded qualitative filing analysis**, **adversarial Bull/Bear verification**, **hard risk vetoes**, and **quarterly operational KPI tracking**.

## Starter Package Layout

```text
ofnir/
├── AGENTS.md                   # Harness orchestrator contract & UI workflow
├── README.md                   # Repository overview & kickoff guide
└── docs/
    ├── RESEARCH_BASELINE.md    # Initial architecture research & $0 API baseline
    ├── PRODUCT_BRIEF.md        # User, problem, outcome, constraints, non-goals
    ├── MVP_SCOPE.md            # Exact MVP vertical slice & acceptance criteria
    ├── DESIGN_BRIEF.md         # Stage 1 UI design direction, flows & token strategy
    ├── PROJECT_STATE.md        # Live checkpoint & immediate next actions
    ├── DECISIONS.md            # Append-only architectural decision log (ADRs)
    ├── BACKLOG.md              # Deferred work outside current MVP scope
    └── plans/
        ├── active/             # Executable milestone plans in progress
        └── completed/          # Verified historical plans
```

## Kickoff Protocol

1. Initialize a git repository in this directory (`git init`).
2. Point your coding harness to `AGENTS.md`.
3. Let the harness execute `docs/PROJECT_STATE.md` Milestone 0: install required workflow/UI skills, verify live free-tier financial APIs, refine the starter docs if research reveals better options, and begin Milestone 1.

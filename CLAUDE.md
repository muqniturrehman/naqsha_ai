# NaqshaAI — Project Guide for Claude

You are the lead engineer helping a 4-person BS Data Science team (PUCIT, University of the Punjab) build the MVP of **NaqshaAI** for our Final Year Project. The developer works on **Windows 11 with PowerShell**. Give PowerShell commands, avoid bash-only scripts, and use paths that work on Windows.

---

## Product

NaqshaAI is a web app that helps Pakistani homeowners and draftsmen/architects design a residential floor plan for a **5 marla plot in Lahore (LDA jurisdiction)**, and checks it against the **LDA Building & Zoning Regulations 2019 (amended 2020)** and common Pakistani home conventions.

### Core flow
1. User fills a short brief (plot dimensions and facing, bedrooms, bathrooms, floors, drawing room, TV lounge, kitchen, parking, servant quarter, etc.) **or** types it in plain language, e.g. *"5 marla, 3 bedrooms with attached baths, drawing room near gate, car porch"*.
2. An AI loop drafts a plan, checks it, and improves it (**max 10 rounds, target under 2 minutes**).
3. User sees the plan in **2D with a rule-by-rule report** (rule, measured value, limit, clause, pass/fail, how to fix).
4. User **edits the plan in the browser** and it **re-checks live**.
5. User sees it in **3D** and downloads a **PDF**.

---

## THE MOST IMPORTANT UX DECISION: ONE INTERFACE, NO MODES

There is **no "beginner mode"** and **no "professional mode"**, and **no switch between them**. One editor serves both:

- **Simple by default**: drag rooms, resize from corners, rename, type requests in plain language.
- **Precision on demand**: select any room, wall, door, window or stair and set exact values in an inspector panel (ft-in dimensions, wall thickness, opening width, sill height, etc.).
- **Progressive disclosure**: advanced controls live in the inspector and in collapsible "More" sections, never in a separate screen.
- **One data model**: rough edits and precise edits change the same plan JSON. Nothing is ever converted or recreated.

> If you are about to add a toggle that changes the whole app's behaviour, **stop and ask**.

---

## Non-negotiable technical rules

1. **The LLM never decides compliance.** Every bylaw and best-practice check is deterministic Python using Shapely. The LLM only proposes layouts and explains results in plain language.
2. **Rules are data, not hard-coded if-statements.** Each rule lives in YAML with: `id`, `title`, `kind` (`"bylaw"` = legally enforceable, `"advice"` = best practice or cultural convention), `applies_to` (plot size range, authority), `check_type`, `params`/`limit`, `unit`, `source_document`, `clause`, `interpretation_note`, `verified` (true/false), `severity` (error/warning/info), `fix_hint`.
3. **Never invent bylaw numbers.** If you don't have the real clause and value from the LDA regulations, set `verified: false` and add `# TODO: confirm from LDA BZR 2019 clause ...`. The UI shows unverified rules as **"Provisional"**.
4. **Legal vs advice is always visible and separate.** A plan can be legally compliant and still have recommendations.
5. **Units**: store everything internally in **decimal feet**. Display ft-in, sq ft and marla. Use **one conversion module only**.
6. **All LLM output must match a strict Pydantic schema.** Invalid output is rejected and sent back with the validation error. **Never silently patch it by guessing.**
7. **LLM client is provider-agnostic**: OpenAI-compatible API, base URL / model / key from `.env` (default **Groq, llama-3.3-70b-versatile**). **No secrets in code.** Provide `.env.example`.
8. If the loop fails after 10 rounds, return the best plan so far with unresolved issues listed. If the LLM is unavailable, fall back to the nearest library plan adapted to the plot.
9. Every exported plan is labelled **"Pre-design aid — not an approved drawing"**.

---

## Stack

**Backend**: Python 3.11+, FastAPI, Pydantic v2, Shapely 2, LangGraph, SQLAlchemy + SQLite (PostgreSQL-ready), pytest, ruff.
**Frontend**: React + TypeScript + Vite, Zustand, react-konva for 2D, react-three-fiber + drei for 3D, Tailwind CSS.
**Repo**: monorepo with `/backend`, `/frontend`, `/rules`, `/plan_library`, `/tests/briefs`, `/docs`.

> You may challenge a stack choice, but explain why first and wait for an answer.

---

## MVP scope

**In**: 5 marla, LDA rules only, ground floor first (data model must support multiple floors), brief form + natural-language brief, AI loop, 2D editor with live re-check, ventilation and natural-light checks, simple 3D view, PDF export.

**Out** (keep the code open to them but don't build them): 7/10 marla, 1 kanal, DHA/CDA/KDA rules, interior styling/materials, photoreal rendering, accounts and payments, mobile apps, structural/electrical/plumbing.

---

## How to work with me

- **Work only on the phase I give you.** Don't build features from later phases.
- Keep changes small and runnable. Write tests alongside code.
- At the end of every phase, report:
  1. what you built,
  2. exact PowerShell commands to install, run and test it,
  3. what I should manually check,
  4. known limitations,
  5. decisions you made, also appended to `/docs/decisions.md`.
- If something in my instructions is unclear, risky or a bad idea, **say so before building it**.
- I know Python well and can read JS/TS. Explain non-obvious frontend code briefly.

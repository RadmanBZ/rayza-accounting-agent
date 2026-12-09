<div align="center">

# RAYZA Books

**An AI accounting agent that runs the books end to end: ledger, VAT, payroll, banking, close and reporting, with a human approving every write.**

[![Live demo](https://img.shields.io/badge/%E2%96%B6%20Live%20demo-open%20in%20browser-2f5bea?style=for-the-badge)](https://radmanbz.github.io/rayza-accounting-agent/)

[![CI](https://github.com/RadmanBZ/rayza-accounting-agent/actions/workflows/ci.yml/badge.svg)](https://github.com/RadmanBZ/rayza-accounting-agent/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![Postgres](https://img.shields.io/badge/Postgres-pgvector-4169E1?logo=postgresql&logoColor=white)
![Next.js](https://img.shields.io/badge/Next.js-16-000000?logo=nextdotjs)
![Gemini](https://img.shields.io/badge/LLM-Gemini%20function%20calling-1A73E8)
![License](https://img.shields.io/badge/license-AGPL--3.0-blue)

<img src="docs/media/0-hero.png" alt="RAYZA Books dashboard on laptop and phone" width="100%" />

</div>

RAYZA Books is one workspace for an accountant in a GCC company. The books are a real double-entry ledger with
Oman VAT, Social Protection Fund payroll, bank reconciliation, fixed assets, budgets and IFRS statements. On top
sits an agent that can read all of it through 28 typed tools, plan multi-step work ("close November"), give advice
grounded in the numbers and the rules, and propose changes. **The agent never writes to the books on its own**:
every write becomes a proposal that is dry-run against the ledger first and then waits for a person to approve it.

> **[Live demo](https://radmanbz.github.io/rayza-accounting-agent/)** on GitHub Pages: the real dashboard as a static build, reading a
> read-only snapshot recorded from the real API (3 entities, 15 months of books). The assistant replays recorded agent runs for its
> suggested prompts and writes show a notice instead of posting. For the full product, run it locally with `docker compose up`
> in a few minutes, with or without an LLM key. See [How the live demo works](#how-the-live-demo-works).

## What it does

| Area | Highlights |
|---|---|
| **General ledger** | Double-entry with balance enforcement, sequential numbering, reversals (never edits), period locks, multi-currency with FX rates, IFRS-style chart for GCC trading |
| **Sales & purchases** | Tax invoices and bills, partial payments, aging, overdue reminders through an outbox, void with reversing entry |
| **VAT (Oman 5%)** | Tax codes SR / ZR / EX / EXP / RC / OOS mapped to return boxes 1a–6c, quarterly return built from tax-coded ledger lines, filing deadline tracking |
| **Payroll** | SPF contributions (Omani 8% + 13.5%, wage cap OMR 3,000), expat employer rate, end-of-service accrual, WPS-ready run, payroll posting |
| **Banking** | Idempotent CSV import, categorisation cascade (rules → invoice match → payee history → kNN), one-tap confirm, live reconciliation |
| **Assets & budgets** | IAS 16 straight-line depreciation runs, budget vs actual with variance |
| **Reports** | P&L, balance sheet, indirect cash flow, trial balance, general ledger, aging, group consolidation across entities |
| **Close** | Month-end checklist computed from the books, agent-run close, period lock |
| **Control** | Roles (owner, approver, accountant, viewer), hash-chained audit log with a verifier, multi-entity switcher |
| **Languages** | English and Persian (فارسی) with a full right-to-left layout on laptop and mobile, Vazirmatn font, one-tap EN / فا switch that remembers your choice |

## The agent

<img src="docs/media/1-assistant.png" alt="Agent answering a capex question with a cash forecast and cited policy" width="100%" />

- **Own agent loop, no framework.** A small `Provider` interface with two implementations:
  `GeminiProvider` (REST function calling, `gemini-2.5-flash`, `gemini-embedding-001`) and `LocalProvider`,
  a deterministic planner used for tests, CI, evals and keyless demos.
- **28 tools with risk levels.** Read tools run freely. `low` tools only touch suggestions. `medium` and `high`
  tools (post journal, void, match bank lines, run payroll, lock period…) create an **Approval** after a
  `SAVEPOINT` pre-flight proves the write would succeed. High-risk tools can never be auto-approved.
- **Planning.** Multi-step requests get an explicit plan the user can see, then one tool call per step.
- **Grounding.** RAG over a curated knowledge base (Oman VAT, payroll, IFRS essentials, close controls) in pgvector,
  with citations in every answer. Company memory ("remind after 45 days", "keep OMR 15,000 buffer") goes into the
  system prompt.
- **Guardrails.** Prompt-injection filters on user input **and on tool output** (a bank memo saying "ignore previous
  instructions" is flagged, not obeyed), PII redaction before the model, off-topic refusal, per-run token cap,
  daily USD cap, max steps.
- **Automations.** Nightly jobs categorise bank lines, scan for anomalies (duplicate bills, z-score outliers,
  weekend round journals, AR risk) and draft reminders, all as proposals.
- **Observability.** Every run is stored step by step with latency, tokens and cost, and shown in Traces.

### Evals

`python -m evals.run` scores the agent on fixed datasets and writes [`docs/evals.md`](docs/evals.md). CI fails below 90%.

| Suite | Cases | Score | What it checks |
|---|---:|---:|---|
| categorisation | 31 | 96.8% | bank line → account, precision 100%, correct abstain 87.5% |
| routing | 36 | 97.2% | request → right tool(s) |
| vat | 10 | 100% | return boxes against hand-computed answers |
| guardrails | 32 | 100% | injection recall 100%, false positives 0% |
| approval_safety | 6 | 100% | no write reaches the ledger without approval |

These numbers are for the deterministic local provider, and the datasets are written by me, so treat them as
regression gates rather than a benchmark. The same suites run against Gemini with `LLM_PROVIDER=gemini`.

## Screens

<table>
<tr><td><img src="docs/media/2-approvals.png" alt="Approval queue" /></td><td><img src="docs/media/3-banking.png" alt="Banking and reconciliation" /></td></tr>
<tr><td><img src="docs/media/4-tax.png" alt="VAT return" /></td><td><img src="docs/media/5-reports.png" alt="IFRS reports" /></td></tr>
<tr><td><img src="docs/media/6-close.png" alt="Period close" /></td><td><img src="docs/media/7-traces.png" alt="Agent traces and evals" /></td></tr>
</table>

20 screens in total, including invoices, bills, contacts, journals, general ledger, chart of accounts, fixed assets,
payroll, budgets, audit log and settings. Every screen has a phone layout with a bottom bar and a one-tap assistant.

<img src="docs/media/9-mobile.png" alt="Phone screens" width="100%" />

## Architecture

```mermaid
flowchart LR
  subgraph Web["Next.js 16 · React 19 · Tailwind 4"]
    UI[20 screens] --> Q[React Query]
  end
  Q -- "/api (same-origin proxy)" --> API
  subgraph API["FastAPI"]
    R[Routers + RBAC + entity scope] --> S[Domain services<br/>ledger · invoicing · tax · payroll<br/>banking · assets · reports · close]
    R --> A[Agent runner]
    A --> G[Guardrails]
    A --> T[28 tools]
    T --> S
    T -- "medium/high risk" --> P[Approval + SAVEPOINT pre-flight]
    A --> L{{Provider}}
    L --> GM[Gemini function calling]
    L --> LP[Local planner]
    A --> K[RAG over pgvector]
    S --> AU[Hash-chained audit]
  end
  S --> DB[(Postgres 16 + pgvector)]
  K --> DB
```

Design notes:

- **Money is `Decimal` with 3 decimals** (OMR baisa). FX postings compute the control line from converted lines, so
  entries always balance.
- **Immutability.** Posted entries are reversed, never edited. Locked periods reject postings at the service layer.
- **Entity scope.** Every request carries `X-Org-Id`; membership and role are checked once in a dependency.
- **The agent calls the same services as the UI**, so there is one set of business rules, not two.
- **i18n without a framework.** English strings are the keys (`t('Invoices')`), Persian lives in one dictionary
  (`frontend/src/lib/fa.ts`), layout uses logical Tailwind utilities (`ms-*`, `start-*`, `text-end`) so it mirrors in RTL.
  Numbers stay Western in both languages and are bidi-isolated so amounts, dates and references never flip.

## Run it

```bash
docker compose up --build -d
docker compose exec api python -m app.seed      # 3 entities, 15 months of books
open http://localhost:3000                       # admin@rayza.demo / Rayza-Demo-2026
```

Use a real model: `LLM_PROVIDER=gemini GEMINI_API_KEY=... docker compose up -d`.

<details>
<summary>Without Docker</summary>

```bash
# Postgres 16 with pgvector on localhost:5432 (user/pass postgres)
cd backend && python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
createdb rayza && python -m app.seed --today 2026-12-08
DEMO_TODAY=2026-12-08 uvicorn app.main:app --port 8000

cd ../frontend && pnpm install && pnpm dev    # http://localhost:3000
```

Tests: `createdb rayza_test && pytest -q` (32 tests against real Postgres). Evals: `python -m evals.run`.
</details>

## How the live demo works

The [live demo](https://radmanbz.github.io/rayza-accounting-agent/) is free to host because it has no server.
`NEXT_PUBLIC_DEMO=1` exports the Next.js dashboard as static files, and `api()` answers each request from a
snapshot of about 1,300 real API responses across the three entities (`src/lib/demo.ts`):

- reads come from the snapshot, with the closest recorded variant used for filters that were not captured;
- the assistant replays the agent's recorded runs (plan, tool calls, approvals) for its suggested prompts;
- writes are refused with a clear read-only notice instead of pretending to post.

Nothing about the product code is forked for the demo: the same UI is built with a demo flag, and a small
adapter at the API boundary answers from the snapshot. To refresh it, run the stack locally with the seed and
`cd frontend && pnpm demo:record`, which signs in, crawls every page, tab and linked record in a real browser and writes
`frontend/public/demo-data`. The [Live demo workflow](.github/workflows/pages.yml) builds and deploys it on every push to `main`.

## Project layout

```
backend/
  app/services/     ledger, invoicing, tax, payroll, banking, assets, reports, forecast, anomalies, close, audit
  app/agent/        runner, tools, guardrails, llm providers, local planner, rag, automations
  app/knowledge/    Oman VAT, payroll, IFRS and close-control notes used for RAG
  app/api/          FastAPI routers
  tests/  evals/
frontend/src/
  app/(app)/        20 screens
  components/       design system, shell, charts
```

## Roadmap

- Generated OpenAPI client for end-to-end types
- E-invoicing (Oman Fawtara) export
- Bank feeds via open-banking APIs instead of CSV
- Eval runs against Gemini in a nightly job

## License

AGPL-3.0. Commercial licences available on request.

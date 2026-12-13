# UX, Technical & Product Audit (Phase 0)

**Note:** Interactive Chrome DevTools browser walkthrough was unavailable because Chrome remote debugging (`DevToolsActivePort`) was not running in this environment. Audit findings below combine live HTTP/API verification across all 11 routes with full source-code inspection of all 11 React pages and backend modules.

---

## 1. Per-Page Audit (All 11 Existing Routes)

| # | Page / Route | Current State | Issues Found |
|---|---|---|---|
| 1 | Dashboard (`/`) | Renders 6 KPIs, 2 Recharts, 2 tables, 3 alert/activity cards | No explicit `"Synthetic Data"` watermark/badge on KPIs; `any` types in state; no trend deltas vs previous period. |
| 2 | Food Items (`/food-items`) | Full CRUD table + modal + search/slot filter | Uses `any` for form state; no sorting on table headers; no delete confirmation dialog. |
| 3 | Daily Records (`/daily-records`) | Paginated table, censoring/mismatch filters, CSV import preview/commit, export | Reconciliation mismatch has no one-click fix workflow; CSV export lacks formula-injection (`=`, `+`, `-`, `@`) sanitization. |
| 4 | Inventory & EDA (`/inventory`) | Data quality KPIs, provenance table, leakage checks, DOW chart | No closure-day quick editor (NFR-03); static layout without interactive outlier inspection. |
| 5 | Demand Forecast (`/forecast`) | Date/slot selector, ComposedChart, forecast table, AT-01 censoring badge | Hard-coded default date `2026-12-08`; forecast chart lacks historical sales context, event markers, and closure shading. |
| 6 | Preparation Planner (`/planner`) | Policy/penalty controls, plan table, Newsvendor explanation, Override modal | Hard-coded default date `2026-12-09`; not mobile-first (dense 9-column table); lacks one-tap Accept, Explain Drawer, and printable kitchen prep-sheet PDF. |
| 7 | Cost Simulator (`/simulator`) | Penalty slider (`0-120`), 3 policy cards, waste vs lost-sales chart | Lacks like-for-like cost evaluation table, break-even penalty per item, and animated before/after deltas; missing `<AssumptionsBadge />`. |
| 8 | Analytics & Reports (`/reports`) | 12 report types, slot filter, CSV/PDF export | Uses `any` state; lacks `<AssumptionsBadge />` on cost reports. |
| 9 | Model Performance (`/model-performance`) | Active model KPIs, logs toggle, holdout comparison, per-item errors | Missing rolling-origin (4-5 fold) results, censoring strategy comparison table, and Mentor Holdout CSV scoring UI. |
| 10 | Event Calendar (`/events`) | Event cards, Add Event modal, Cancel Event button | Event cancellation doesn't preview impacted items; lacks `days_to_event` visibility. |
| 11 | Settings (`/settings`) | Cost assumption form (`shortage_penalty`, `disposal_cost`, service levels) | No demo data reset button, no auth/role indicator, no team variant config viewer. |

## 2. Cross-Cutting Findings

- **Security / Auth:** No JWT authentication (`manager` vs `viewer`), no rate limiting on upload/train, silent `except Exception: pass` in `main.py` lifespan.
- **Performance / Bundle:** Main JS bundle is `697.50 kB` (`188.03 kB` gzip) with no route-level `React.lazy` code splitting; external Google Fonts `<link>` in `index.html`.
- **Accessibility & Mobile:** No mobile bottom navigation bar, no `Ctrl/Cmd+K` command palette, no `prefers-reduced-motion` handling, no `aria` summaries for charts, `any` used across `api.ts` and pages.

---

## 3. Prioritized Backlog (P0 / P1 / P2)

### P0 — Correctness & SRS Compliance (Phase 1)
1. **Regenerate synthetic dataset** (`scripts/generate_synthetic_data.py`) with realistic 10–25% overall censoring rate and hidden `data/synthetic/_ground_truth_demand.csv`.
2. **Compare 3 censoring strategies** (naive, exclude-censored, EM/iterative censoring-aware imputation) against ground truth; save `censoring_strategy_comparison.csv` + figure; evaluate on censored days too.
3. **Fix event effect (AT-02)** across all candidate models so cancelling an event moves forecast & prep meaningfully for affected items and leaves unaffected items unchanged.
4. **Fix uncertainty & Newsvendor math**: remove hard-coded `-3/+3` and `-2/+2` floors, use empirical quantile/count distribution, verify expected cost vs Monte Carlo (<2% tolerance).
5. **Add 4–5 fold rolling-origin backtesting**, refit selected model on `train + val`, add Mentor Holdout CSV scoring endpoint, and remove/pin optional XGBoost.
6. **Fix AT-03 cost evaluation** (same evaluation cost matrix across policies, sensitivity curve 0–100, break-even penalty, reusable `<AssumptionsBadge />`).
7. **Centralize food-safety/shelf-life rules (NFR-01)** with hard caps, two-batch suggestion, and explicit constraint explanation.

### P1 — Backend Hardening & Premium UI/UX (Phases 2–3)
8. **Backend hardening**: logged startup errors + `/ready` endpoint, feature cache with invalidation, JWT auth (`manager` / `viewer`), rate limiting, CSV formula-injection protection, background training job polling, structured logging + request IDs, Alembic + Postgres support, pinned requirements.
9. **Design system & Today's Prep Sheet home**: design tokens, self-hosted fonts, typed API responses (zero `any`), dynamic next-service-date default, Today's Prep Sheet, Explain Drawer, What-If Panel, enhanced Forecast Chart, Data Quality screen, mobile bottom nav, `Ctrl/Cmd+K` command palette, route code-splitting.

### P2 — Evidence-Grade Testing, Deployment & Submission Pack (Phases 4–6)
10. **Testing**: Hypothesis property tests, ML no-leakage & regression gate tests, >=85% backend coverage, Vitest + RTL + MSW frontend tests, Playwright E2E with screenshots + axe + Lighthouse CI (>=90), Locust/k6 load test, `pip-audit` & `npm audit`, GitHub Actions CI.
11. **Deployment**: Multi-stage `Dockerfile`, `docker-compose.yml`, Postgres + Alembic + idempotent seed + demo reset, Render/Railway/Fly deploy + `scripts/smoke_test.py` against live HTTPS URL.
12. **Submission Pack**: `TEST_PLAN.md`, `AI_USAGE.md`, `config/team_variant.yaml`, regenerated `final_report.pdf` (8 sections), surprising demand day write-up, updated `demo_script.md`, "I can explain this" cheat sheet.

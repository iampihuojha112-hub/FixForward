# Testing guide

Everything below was run by the author in a Linux sandbox unless marked **not run**. None of it touches a real Supabase project.

## Quick commands (Windows PowerShell; replace python with your venv's python)
| What | Command | Needs |
|---|---|---|
| Backend unit + permission tests | `cd backend; python -m pytest -q --ignore=tests/integration` | `pip install -r requirements.txt` |
| ML script tests | `python -m pytest ml\tests -q` | `pip install pyyaml pillow scikit-learn` |
| Frontend types + unit tests | `cd frontend; npx tsc --noEmit; npx vitest run` | `npm install` |
| Frontend production build | `cd frontend; $env:NEXT_PUBLIC_SUPABASE_URL="https://x.supabase.co"; $env:NEXT_PUBLIC_SUPABASE_ANON_KEY="x"; npx next build` | |
| Frontend/backend contract | `python scripts/contract_check.py` | backend deps |
| Translation keys | `python scripts/i18n_key_check.py` | |
| Text not translated (information only) | `python scripts/hardcoded_text_scan.py` | |

## Database tests (Linux or WSL only)
`sudo bash database/tests/run_db_tests.sh`
Installs nothing. Needs PostgreSQL 16 + pgvector (`sudo apt install postgresql postgresql-16-pgvector`). It builds a **new** database `fftest`, adds a tiny stand-in for Supabase's `auth`/`storage` objects (`supabase_stub.sql`), applies migrations 001-006 in order, and runs `test_006_resolution_and_models.sql` and `test_rls_and_workflows.sql` (73 checks in total: isolation, roles, triggers, audit, storage rules, vector search, onboarding, resolution summary, model selection).
**This is not Supabase.** To repeat the isolation checks on your own project, adapt `test_rls_and_workflows.sql` by removing `supabase_stub.sql` and using two real test users (see the comments at the top of that file).

## Live-stack test (Linux or WSL only)
`sudo PY=python bash database/tests/run_live_stack_tests.sh`
Starts a real PostgREST (download v12.2.12 from github.com/PostgREST/postgrest/releases to `/tmp/pgrst/postgrest`) in front of the test database, and runs `backend/tests/integration/test_live_stack.py`: 16 scenarios through the real FastAPI backend (both user journeys, filters, risk, members, categories, audit, and direct PostgREST calls with other users' tokens). Not covered: Supabase Auth, Supabase Storage, the Supabase gateway.

## Browser journeys (**not run by the author**)
`frontend/e2e/journeys.spec.ts` (Playwright). Prerequisites: backend and frontend running against your Supabase project; two accounts in the same organization (one Administrator, one Reporter).
```powershell
cd frontend
npx playwright install chromium
$env:E2E_ADMIN_EMAIL="..."; $env:E2E_ADMIN_PASSWORD="..."; $env:E2E_REPORTER_EMAIL="..."; $env:E2E_REPORTER_PASSWORD="..."
npx playwright test
```
It drives: language persistence, report with photo, admin review + info request + resolve, reporter reply + reopen + notifications, and a reporter blocked from admin data.

## What a pass means
- Passing B1/B2/B3 proves my logic, SQL rules and API behave as designed on real PostgreSQL/PostgREST.
- It does **not** prove Supabase Auth/Storage behaviour, the look of any page, or any AI/ML output.

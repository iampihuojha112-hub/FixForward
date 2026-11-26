# Supabase setup

1. Create a project at supabase.com.
2. **SQL Editor**: run, in this order, `database/migrations/001_core.sql`, `002_rls.sql`, `003_search.sql`, `004_triggers.sql`, `005_workflows.sql`, `006_resolution_and_model_selection.sql`.
   - If `create extension vector` fails, enable "vector" under Database > Extensions first.
   - `005` creates a trigger on `auth.users` (to create a profile at sign-up). If the editor refuses, send me the exact message.
   - These six files ran cleanly on PostgreSQL 16 + pgvector with a stand-in for `auth`/`storage`. **They have not been run on real Supabase.** Expect at most small differences around `auth` and `storage`.
3. **Authentication > Providers**: keep Email on. For quick local testing you may turn off "Confirm email". Under URL configuration add `http://localhost:3000/reset-password` to the allowed redirect URLs (password reset).
4. **Project Settings > API**: copy
   - Project URL -> `SUPABASE_URL` and `NEXT_PUBLIC_SUPABASE_URL`
   - anon public key -> `SUPABASE_ANON_KEY` and `NEXT_PUBLIC_SUPABASE_ANON_KEY`
   - JWT Secret -> `SUPABASE_JWT_SECRET` (backend only)
   If your project signs tokens with newer asymmetric keys, the backend will say "Invalid or expired token" (see TROUBLESHOOTING.md).
5. The buckets `evidence` and `documents` and their rules come from `002` and `005`. Evidence files are stored as `<organization-id>/<report-id>/<file>`; only the report's reporter and the organization's administrators can read them.
6. Register, create an organization on the onboarding page (you become its Administrator), share its invite code with Reporters.
7. **Optional:** `SUPABASE_SERVICE_ROLE_KEY` in `backend/.env` lets the system look for duplicates and re-score priority the moment a report is submitted. Without it, this happens when an administrator opens the report. Keep this key on the server only; it bypasses all security rules. Leave it empty if unsure.

## Check your own isolation (do this before inviting anyone)
Create two organizations with two different users. Then, in the browser's network tab or with curl, request another organization's data with your token, for example `GET <SUPABASE_URL>/rest/v1/reports` as the second user. You must get an empty list.

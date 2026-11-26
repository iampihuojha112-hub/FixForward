# Architecture
```
Browser (Next.js) --JWT--> FastAPI --user's JWT--> Supabase PostgREST/Storage (RLS enforces tenant walls)
                                  \--> CV model (ultralytics, optional)   \--> embeddings (sentence-transformers, optional)
                                  \--> LLM provider (server-side key)
```
- **Isolation, three layers:** (1) backend checks membership/role per request, (2) every query runs with the caller's JWT so Postgres RLS applies,
  (3) storage paths start with the organization id and storage policies check it. The backend holds no service-role key.
- **Triggers** (`004_triggers.sql`) write status history and notifications, so reporters never need rights on other users' notifications.
- **Priority** is a rule-based, explained score. **Risk alerts** are pattern-based. Neither claims to be ML or a diagnosis.
- **Duplicates** are computed when an admin opens a report (reporters cannot see other reporters' reports, by design).
- **Layers in backend/app:** `api/` routes, `core/` auth+config, `services/` logic, `repositories/` database client.

## Added after the audit
- `005_workflows.sql`: comments, reporter reopen/respond functions, member management functions (last-admin protection), database-written audit trail, storage rules limited to the report's reporter or admins, same-organization integrity triggers, profile creation at sign-up.
- Optional privileged client (`SUPABASE_SERVICE_ROLE_KEY`): used only by the post-submission system job (duplicate analysis and re-scoring), never to answer a user's data request.
- `006`: resolution summary on reports (visible to the reporter, audited) and one selected model per organization.
- Computer vision inference supports YOLO (`.pt`) and Faster R-CNN/SSD (`.pth` + `model.json`).

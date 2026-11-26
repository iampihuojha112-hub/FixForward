-- FixForward core schema. Every tenant table carries organization_id.
create extension if not exists pgcrypto;
create extension if not exists vector;

create type org_type as enum ('education','healthcare','corporate','residential','industrial','public');
create type member_role as enum ('reporter','admin');
create type report_status as enum ('submitted','under_review','info_requested','assigned','in_progress','resolved','verified','reopened');
create type priority_level as enum ('low','medium','high','critical');
create type alert_status as enum ('open','acknowledged','investigating','addressed','dismissed');

create table organizations(
  id uuid primary key default gen_random_uuid(),
  name text not null check (length(name) between 2 and 120),
  org_type org_type not null,
  invite_code text unique not null default encode(gen_random_bytes(6),'hex'),
  settings jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now());

create table profiles(
  user_id uuid primary key references auth.users(id) on delete cascade,
  full_name text,
  preferred_language text not null default 'en' check (preferred_language in ('en','hi','kn')),
  created_at timestamptz not null default now());

create table memberships(
  id uuid primary key default gen_random_uuid(),
  organization_id uuid not null references organizations(id) on delete cascade,
  user_id uuid not null references auth.users(id) on delete cascade,
  role member_role not null,
  created_at timestamptz not null default now(),
  unique(organization_id,user_id));
create index on memberships(user_id);

create table locations(
  id uuid primary key default gen_random_uuid(),
  organization_id uuid not null references organizations(id) on delete cascade,
  parent_id uuid references locations(id) on delete set null,
  kind text not null default 'area' check (kind in ('site','building','floor','room','area','asset')),
  name text not null,
  latitude double precision check (latitude between -90 and 90),
  longitude double precision check (longitude between -180 and 180));
create index on locations(organization_id);

create table categories(
  id uuid primary key default gen_random_uuid(),
  organization_id uuid not null references organizations(id) on delete cascade,
  key text not null,
  labels jsonb not null default '{}'::jsonb,   -- {"en":"..","hi":"..","kn":".."}
  weight int not null default 5 check (weight between 0 and 10),
  risk_group text,                              -- categories sharing a group are analysed together
  unique(organization_id,key));

create table reports(
  id uuid primary key default gen_random_uuid(),
  organization_id uuid not null references organizations(id) on delete cascade,
  reporter_id uuid not null references auth.users(id),
  title text not null check (length(title) between 3 and 200),
  description text not null check (length(description) between 5 and 5000),
  category_id uuid references categories(id),
  location_id uuid references locations(id),
  latitude double precision, longitude double precision,
  severity smallint not null default 3 check (severity between 1 and 5),
  safety_risk boolean not null default false,
  status report_status not null default 'submitted',
  priority priority_level not null default 'medium',
  priority_score int not null default 0,
  priority_explanation jsonb not null default '[]'::jsonb,
  priority_override_reason text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  resolved_at timestamptz);
create index on reports(organization_id,status);
create index on reports(organization_id,location_id,created_at);

create table report_evidence(
  id uuid primary key default gen_random_uuid(),
  organization_id uuid not null references organizations(id) on delete cascade,
  report_id uuid not null references reports(id) on delete cascade,
  storage_path text not null,
  kind text not null default 'issue' check (kind in ('issue','repair')),
  created_at timestamptz not null default now());

create table detections(
  id uuid primary key default gen_random_uuid(),
  organization_id uuid not null references organizations(id) on delete cascade,
  report_id uuid not null references reports(id) on delete cascade,
  evidence_id uuid references report_evidence(id) on delete cascade,
  model_version text not null,
  results jsonb not null,                       -- [{label,confidence,box:[x1,y1,x2,y2]}]
  created_at timestamptz not null default now());

create table duplicate_candidates(
  id uuid primary key default gen_random_uuid(),
  organization_id uuid not null references organizations(id) on delete cascade,
  report_id uuid not null references reports(id) on delete cascade,
  other_report_id uuid not null references reports(id) on delete cascade,
  score real not null, method text not null, evaluation_version text,
  decision text check (decision in ('duplicate','distinct')),
  decided_by uuid references auth.users(id),
  created_at timestamptz not null default now(),
  unique(report_id,other_report_id));

create table assignees(
  id uuid primary key default gen_random_uuid(),
  organization_id uuid not null references organizations(id) on delete cascade,
  name text not null, kind text not null default 'person' check (kind in ('person','team')), contact text);

create table assignments(
  id uuid primary key default gen_random_uuid(),
  organization_id uuid not null references organizations(id) on delete cascade,
  report_id uuid not null references reports(id) on delete cascade,
  assignee_id uuid not null references assignees(id),
  assigned_by uuid references auth.users(id),
  created_at timestamptz not null default now());

create table maintenance_updates(
  id uuid primary key default gen_random_uuid(),
  organization_id uuid not null references organizations(id) on delete cascade,
  report_id uuid not null references reports(id) on delete cascade,
  author_id uuid references auth.users(id), note text not null,
  created_at timestamptz not null default now());

create table status_history(
  id uuid primary key default gen_random_uuid(),
  organization_id uuid not null references organizations(id) on delete cascade,
  report_id uuid not null references reports(id) on delete cascade,
  from_status report_status, to_status report_status not null,
  changed_by uuid references auth.users(id), reason text,
  created_at timestamptz not null default now());

create table notifications(
  id uuid primary key default gen_random_uuid(),
  organization_id uuid not null references organizations(id) on delete cascade,
  user_id uuid not null references auth.users(id) on delete cascade,
  kind text not null, title text not null, body text,
  report_id uuid references reports(id) on delete cascade,
  read_at timestamptz, created_at timestamptz not null default now());
create index on notifications(user_id,read_at);

create table audit_logs(
  id uuid primary key default gen_random_uuid(),
  organization_id uuid not null references organizations(id) on delete cascade,
  actor_id uuid, action text not null, entity text, entity_id uuid,
  detail jsonb, created_at timestamptz not null default now());

create table risk_alerts(
  id uuid primary key default gen_random_uuid(),
  organization_id uuid not null references organizations(id) on delete cascade,
  location_id uuid references locations(id) on delete set null,
  group_key text not null, window_days int not null,
  report_ids uuid[] not null, categories text[] not null default '{}',
  trend text, explanation text not null,
  status alert_status not null default 'open',
  created_at timestamptz not null default now(),
  unique(organization_id,group_key,window_days,status) deferrable initially deferred);

create table documents(
  id uuid primary key default gen_random_uuid(),
  organization_id uuid not null references organizations(id) on delete cascade,
  title text not null, storage_path text, version int not null default 1,
  status text not null default 'pending' check (status in ('pending','indexed','failed')),
  error text, uploaded_by uuid references auth.users(id),
  created_at timestamptz not null default now());

create table document_chunks(
  id uuid primary key default gen_random_uuid(),
  organization_id uuid not null references organizations(id) on delete cascade,
  document_id uuid not null references documents(id) on delete cascade,
  chunk_index int not null, page int, section text, content text not null,
  embedding vector(384),
  tsv tsvector generated always as (to_tsvector('simple', content)) stored);
create index on document_chunks(organization_id,document_id);
create index on document_chunks using gin(tsv);
create index on document_chunks using hnsw (embedding vector_cosine_ops);

create table ai_conversations(
  id uuid primary key default gen_random_uuid(),
  organization_id uuid not null references organizations(id) on delete cascade,
  user_id uuid not null references auth.users(id) on delete cascade,
  created_at timestamptz not null default now());
create table ai_messages(
  id uuid primary key default gen_random_uuid(),
  organization_id uuid not null references organizations(id) on delete cascade,
  conversation_id uuid not null references ai_conversations(id) on delete cascade,
  role text not null check (role in ('user','assistant')),
  content text not null, sources jsonb, created_at timestamptz not null default now());

create table model_registry(
  id uuid primary key default gen_random_uuid(),
  organization_id uuid not null references organizations(id) on delete cascade,
  architecture text not null, version text not null, dataset text,
  state text not null default 'candidate'
    check (state in ('candidate','configured','training','trained','evaluated','deployed')),
  class_mapping jsonb, train_config jsonb, seed int,
  metrics jsonb,            -- ONLY real numbers produced by ml/computer_vision/evaluate.py
  artifact_path text, code_version text, trained_at timestamptz,
  created_at timestamptz not null default now(),
  unique(organization_id,architecture,version));

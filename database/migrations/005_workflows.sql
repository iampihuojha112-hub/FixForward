-- 005: workflows added after the audit: comments, reporter actions, members, audit, tighter storage, same-org integrity.

-- ---------- profile row created automatically at sign-up ----------
create or replace function public.handle_new_user() returns trigger
language plpgsql security definer set search_path=public as $$
begin
  insert into profiles(user_id, full_name, preferred_language)
  values (new.id, nullif(new.raw_user_meta_data->>'full_name',''),
          case when new.raw_user_meta_data->>'preferred_language' in ('en','hi','kn') then new.raw_user_meta_data->>'preferred_language' else 'en' end)
  on conflict (user_id) do nothing;
  return new; end $$;
create trigger on_auth_user_created after insert on auth.users for each row execute function public.handle_new_user();

-- ---------- data rules ----------
alter table reports add constraint reports_coords_pair check ((latitude is null) = (longitude is null));
alter table documents drop constraint documents_status_check;
alter table documents add constraint documents_status_check check (status in ('pending','indexed','failed','superseded'));
create index on audit_logs(organization_id, created_at desc);

create or replace function public.uuid_or_null(t text) returns uuid language plpgsql immutable as
$$ begin return t::uuid; exception when others then return null; end $$;

-- ---------- same-organization integrity (a row can never point at another organization's row) ----------
create or replace function public.enforce_same_org() returns trigger
language plpgsql security definer set search_path=public as $$
declare spec text; col text; tbl text; v uuid; ok boolean;
begin
  foreach spec in array TG_ARGV loop
    col := split_part(spec,':',1); tbl := split_part(spec,':',2);
    v := nullif(to_jsonb(new)->>col,'')::uuid;
    if v is not null then
      execute format('select exists(select 1 from public.%I where id=$1 and organization_id=$2)', tbl) into ok using v, new.organization_id;
      if not ok then raise exception 'FixForward: % points to another organization', col using errcode='23514'; end if;
    end if;
  end loop;
  return new; end $$;
create trigger same_org before insert or update on reports for each row execute function enforce_same_org('category_id:categories','location_id:locations');
create trigger same_org before insert or update on locations for each row execute function enforce_same_org('parent_id:locations');
create trigger same_org before insert or update on assignments for each row execute function enforce_same_org('report_id:reports','assignee_id:assignees');
create trigger same_org before insert or update on report_evidence for each row execute function enforce_same_org('report_id:reports');
create trigger same_org before insert or update on detections for each row execute function enforce_same_org('report_id:reports','evidence_id:report_evidence');
create trigger same_org before insert or update on duplicate_candidates for each row execute function enforce_same_org('report_id:reports','other_report_id:reports');
create trigger same_org before insert or update on maintenance_updates for each row execute function enforce_same_org('report_id:reports');
create trigger same_org before insert or update on risk_alerts for each row execute function enforce_same_org('location_id:locations');
create trigger same_org before insert or update on document_chunks for each row execute function enforce_same_org('document_id:documents');

-- ---------- comments (info requests, reporter replies, reopen requests) ----------
create table report_comments(
  id uuid primary key default gen_random_uuid(),
  organization_id uuid not null references organizations(id) on delete cascade,
  report_id uuid not null references reports(id) on delete cascade,
  author_id uuid references auth.users(id),
  kind text not null check (kind in ('info_request','reporter_response','reopen_request','note')),
  body text not null check (length(body) between 1 and 2000),
  created_at timestamptz not null default now());
create index on report_comments(report_id, created_at);
create trigger same_org before insert or update on report_comments for each row execute function enforce_same_org('report_id:reports');
alter table report_comments enable row level security;
create policy rc_read on report_comments for select using (is_admin(organization_id) or exists(select 1 from reports r where r.id=report_id and r.reporter_id=auth.uid()));
create policy rc_admin_insert on report_comments for insert with check (is_admin(organization_id) and author_id=auth.uid());

-- status trigger v2: if the REPORTER caused the change, admins are notified instead of the reporter
create or replace function public.on_report_status() returns trigger
language plpgsql security definer set search_path=public as $$
declare by_reporter boolean := (auth.uid() is not null and auth.uid()=new.reporter_id and not is_admin(new.organization_id));
begin
  if new.status is distinct from old.status then
    new.updated_at := now();
    if new.status in ('resolved','verified') and new.resolved_at is null then new.resolved_at := now(); end if;
    if new.status = 'reopened' then new.resolved_at := null; end if;
    insert into status_history(organization_id,report_id,from_status,to_status,changed_by)
      values (new.organization_id,new.id,old.status,new.status,auth.uid());
    if by_reporter then
      insert into notifications(organization_id,user_id,kind,title,body,report_id)
        select new.organization_id,m.user_id,'reporter_'||new.status::text,new.title,'The reporter changed the status to '||new.status::text,new.id
        from memberships m where m.organization_id=new.organization_id and m.role='admin';
    else
      insert into notifications(organization_id,user_id,kind,title,body,report_id)
        values (new.organization_id,new.reporter_id,'status_'||new.status::text,new.title,'Status changed to '||new.status::text,new.id);
    end if;
  end if;
  return new; end $$;

create or replace function public.reporter_reopen(p_report uuid, p_reason text) returns void
language plpgsql security definer set search_path=public as $$
declare r reports%rowtype; begin
  select * into r from reports where id=p_report;
  if not found or r.reporter_id is distinct from auth.uid() then raise exception 'not allowed' using errcode='42501'; end if;
  if r.status not in ('resolved','verified') then raise exception 'only resolved or verified reports can be reopened'; end if;
  if length(trim(coalesce(p_reason,''))) < 3 then raise exception 'a reason is required'; end if;
  insert into report_comments(organization_id,report_id,author_id,kind,body) values (r.organization_id,r.id,auth.uid(),'reopen_request',trim(p_reason));
  update reports set status='reopened' where id=p_report;
end $$;

create or replace function public.reporter_respond(p_report uuid, p_message text) returns void
language plpgsql security definer set search_path=public as $$
declare r reports%rowtype; begin
  select * into r from reports where id=p_report;
  if not found or r.reporter_id is distinct from auth.uid() then raise exception 'not allowed' using errcode='42501'; end if;
  if r.status <> 'info_requested' then raise exception 'no information was requested for this report'; end if;
  if length(trim(coalesce(p_message,''))) < 1 then raise exception 'a message is required'; end if;
  insert into report_comments(organization_id,report_id,author_id,kind,body) values (r.organization_id,r.id,auth.uid(),'reporter_response',trim(p_message));
  update reports set status='under_review' where id=p_report;
end $$;
grant execute on function public.reporter_reopen(uuid,text), public.reporter_respond(uuid,text) to authenticated;
revoke execute on function public.reporter_reopen(uuid,text), public.reporter_respond(uuid,text) from anon, public;

-- ---------- recurring-risk alerts notify admins ----------
create or replace function public.on_risk_alert() returns trigger
language plpgsql security definer set search_path=public as $$
begin
  insert into notifications(organization_id,user_id,kind,title,body)
    select new.organization_id,m.user_id,'risk_alert','Recurring risk: '||array_to_string(new.categories,', '),new.explanation
    from memberships m where m.organization_id=new.organization_id and m.role='admin';
  return new; end $$;
create trigger trg_risk_alert after insert on risk_alerts for each row execute function public.on_risk_alert();

-- ---------- member management ----------
create or replace function public.org_members(p_org uuid)
returns table(user_id uuid, role member_role, full_name text, email text, joined_at timestamptz)
language sql stable security definer set search_path=public as $$
  select m.user_id, m.role, p.full_name, u.email::text, m.created_at
  from memberships m left join profiles p on p.user_id=m.user_id left join auth.users u on u.id=m.user_id
  where m.organization_id=p_org and is_admin(p_org) order by m.created_at $$;

create or replace function public.set_member_role(p_org uuid, p_user uuid, p_role member_role) returns void
language plpgsql security definer set search_path=public as $$
begin
  if not is_admin(p_org) then raise exception 'administrator role required' using errcode='42501'; end if;
  if p_role <> 'admin' and (select role from memberships where organization_id=p_org and user_id=p_user)='admin'
     and (select count(*) from memberships where organization_id=p_org and role='admin') <= 1 then
    raise exception 'an organization must keep at least one administrator'; end if;
  update memberships set role=p_role where organization_id=p_org and user_id=p_user;
end $$;

create or replace function public.remove_member(p_org uuid, p_user uuid) returns void
language plpgsql security definer set search_path=public as $$
begin
  if not is_admin(p_org) then raise exception 'administrator role required' using errcode='42501'; end if;
  if (select role from memberships where organization_id=p_org and user_id=p_user)='admin'
     and (select count(*) from memberships where organization_id=p_org and role='admin') <= 1 then
    raise exception 'an organization must keep at least one administrator'; end if;
  delete from memberships where organization_id=p_org and user_id=p_user;
end $$;
grant execute on function public.org_members(uuid), public.set_member_role(uuid,uuid,member_role), public.remove_member(uuid,uuid) to authenticated;
revoke execute on function public.org_members(uuid), public.set_member_role(uuid,uuid,member_role), public.remove_member(uuid,uuid) from anon, public;

-- ---------- reporters may read/write CV results for their own reports ----------
create policy det_reporter_read on detections for select using (exists(select 1 from reports r where r.id=report_id and r.reporter_id=auth.uid()));
create policy det_reporter_insert on detections for insert with check (exists(select 1 from reports r where r.id=report_id and r.reporter_id=auth.uid() and r.organization_id=detections.organization_id));

-- ---------- storage: reporters only touch files of THEIR OWN reports ----------
drop policy if exists ev_obj_read on storage.objects;
drop policy if exists ev_obj_write on storage.objects;
drop policy if exists doc_obj_write on storage.objects;
drop policy if exists doc_obj_delete on storage.objects;
create policy obj_read on storage.objects for select using (
  (bucket_id='documents' and is_admin(uuid_or_null((storage.foldername(name))[1])))
  or (bucket_id='evidence' and (is_admin(uuid_or_null((storage.foldername(name))[1]))
      or exists(select 1 from reports r where r.id=uuid_or_null((storage.foldername(name))[2])
                and r.organization_id=uuid_or_null((storage.foldername(name))[1]) and r.reporter_id=auth.uid()))));
create policy obj_insert on storage.objects for insert with check (
  (bucket_id='documents' and is_admin(uuid_or_null((storage.foldername(name))[1])))
  or (bucket_id='evidence' and (is_admin(uuid_or_null((storage.foldername(name))[1]))
      or exists(select 1 from reports r where r.id=uuid_or_null((storage.foldername(name))[2])
                and r.organization_id=uuid_or_null((storage.foldername(name))[1]) and r.reporter_id=auth.uid()))));
create policy obj_delete on storage.objects for delete using (bucket_id='documents' and is_admin(uuid_or_null((storage.foldername(name))[1])));

-- ---------- audit trail (written by the database, so it cannot be skipped by a buggy API route) ----------
create or replace function public.audit_row() returns trigger
language plpgsql security definer set search_path=public as $$
declare rec jsonb; old_rec jsonb; org uuid;
begin
  rec := to_jsonb(coalesce(new, old)) - 'description' - 'content' - 'embedding' - 'tsv';
  org := coalesce(nullif(rec->>'organization_id','')::uuid, case when TG_TABLE_NAME='organizations' then (rec->>'id')::uuid end);
  if org is null then return coalesce(new, old); end if;
  old_rec := case when TG_OP='UPDATE' then to_jsonb(old) - 'description' - 'content' - 'embedding' - 'tsv' end;
  insert into audit_logs(organization_id,actor_id,action,entity,entity_id,detail)
    values (org, auth.uid(), lower(TG_OP), TG_TABLE_NAME, nullif(rec->>'id','')::uuid,
            case when TG_OP='UPDATE' then jsonb_build_object('before',old_rec,'after',rec) else rec end);
  return coalesce(new, old); end $$;
create trigger audit after update on reports for each row when (old.status is distinct from new.status or old.priority is distinct from new.priority or old.priority_override_reason is distinct from new.priority_override_reason) execute function audit_row();
create trigger audit after insert on assignments for each row execute function audit_row();
create trigger audit after insert or update or delete on memberships for each row execute function audit_row();
create trigger audit after insert or update or delete on categories for each row execute function audit_row();
create trigger audit after insert or update or delete on locations for each row execute function audit_row();
create trigger audit after insert or update or delete on documents for each row execute function audit_row();
create trigger audit after update on risk_alerts for each row when (old.status is distinct from new.status) execute function audit_row();
create trigger audit after update on duplicate_candidates for each row when (old.decision is distinct from new.decision) execute function audit_row();
create trigger audit after update on organizations for each row execute function audit_row();
create trigger audit after insert or update on model_registry for each row execute function audit_row();

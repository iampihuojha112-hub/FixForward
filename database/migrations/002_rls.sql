-- Tenant isolation. SECURITY DEFINER helpers avoid recursive policy lookups.
create or replace function public.is_member(org uuid) returns boolean
language sql stable security definer set search_path=public as
$$ select exists(select 1 from memberships where organization_id=org and user_id=auth.uid()) $$;
create or replace function public.is_admin(org uuid) returns boolean
language sql stable security definer set search_path=public as
$$ select exists(select 1 from memberships where organization_id=org and user_id=auth.uid() and role='admin') $$;

alter table organizations enable row level security;
alter table profiles enable row level security;
alter table memberships enable row level security;
create policy org_read on organizations for select using (is_member(id));
create policy org_admin_update on organizations for update using (is_admin(id)) with check (is_admin(id));
create policy profile_self on profiles for all using (user_id=auth.uid()) with check (user_id=auth.uid());
create policy member_read on memberships for select using (user_id=auth.uid() or is_admin(organization_id));
create policy member_admin on memberships for all using (is_admin(organization_id)) with check (is_admin(organization_id));

-- Admin-only tables (full access for admins of that org, nothing for anyone else)
do $$ declare t text; begin
 foreach t in array array['assignees','assignments','maintenance_updates','duplicate_candidates','risk_alerts',
   'audit_logs','documents','document_chunks','model_registry','detections']
 loop
  execute format('alter table %I enable row level security',t);
  execute format('create policy admin_all on %I for all using (is_admin(organization_id)) with check (is_admin(organization_id))',t);
 end loop; end $$;

-- Tables every member may read, admins manage
do $$ declare t text; begin
 foreach t in array array['locations','categories'] loop
  execute format('alter table %I enable row level security',t);
  execute format('create policy member_read on %I for select using (is_member(organization_id))',t);
  execute format('create policy admin_write on %I for all using (is_admin(organization_id)) with check (is_admin(organization_id))',t);
 end loop; end $$;

alter table reports enable row level security;
create policy reports_read on reports for select using (is_admin(organization_id) or (is_member(organization_id) and reporter_id=auth.uid()));
create policy reports_insert on reports for insert with check (is_member(organization_id) and reporter_id=auth.uid());
create policy reports_admin_update on reports for update using (is_admin(organization_id)) with check (is_admin(organization_id));

alter table report_evidence enable row level security;
create policy ev_read on report_evidence for select using (is_admin(organization_id) or exists(select 1 from reports r where r.id=report_id and r.reporter_id=auth.uid()));
create policy ev_insert on report_evidence for insert with check (is_admin(organization_id) or exists(select 1 from reports r where r.id=report_id and r.reporter_id=auth.uid() and r.organization_id=report_evidence.organization_id));

alter table status_history enable row level security;
create policy sh_read on status_history for select using (is_admin(organization_id) or exists(select 1 from reports r where r.id=report_id and r.reporter_id=auth.uid()));
create policy sh_admin_write on status_history for insert with check (is_admin(organization_id));

alter table notifications enable row level security;
create policy n_read on notifications for select using (user_id=auth.uid());
create policy n_update on notifications for update using (user_id=auth.uid()) with check (user_id=auth.uid());
create policy n_admin_insert on notifications for insert with check (is_admin(organization_id));

alter table ai_conversations enable row level security;
create policy c_own on ai_conversations for all using (user_id=auth.uid() and is_member(organization_id)) with check (user_id=auth.uid() and is_member(organization_id));
alter table ai_messages enable row level security;
create policy m_own on ai_messages for all
 using (exists(select 1 from ai_conversations c where c.id=conversation_id and c.user_id=auth.uid()))
 with check (exists(select 1 from ai_conversations c where c.id=conversation_id and c.user_id=auth.uid() and c.organization_id=ai_messages.organization_id));

-- Onboarding functions (the only way to create orgs / join them)
create or replace function public.create_organization(p_name text, p_type org_type) returns uuid
language plpgsql security definer set search_path=public as $$
declare oid uuid; begin
  if auth.uid() is null then raise exception 'not authenticated'; end if;
  insert into organizations(name,org_type) values (p_name,p_type) returning id into oid;
  insert into memberships(organization_id,user_id,role) values (oid,auth.uid(),'admin');
  insert into categories(organization_id,key,labels,weight,risk_group) values
   (oid,'water_leak','{"en":"Water leakage","hi":"पानी का रिसाव","kn":"ನೀರಿನ ಸೋರಿಕೆ"}',8,'moisture'),
   (oid,'wall_damage','{"en":"Wall damage","hi":"दीवार की क्षति","kn":"ಗೋಡೆಯ ಹಾನಿ"}',6,'moisture'),
   (oid,'electrical','{"en":"Electrical fault","hi":"बिजली की खराबी","kn":"ವಿದ್ಯುತ್ ದೋಷ"}',9,'electrical'),
   (oid,'road_surface','{"en":"Road or pathway damage","hi":"सड़क या रास्ते की क्षति","kn":"ರಸ್ತೆ ಹಾನಿ"}',5,null),
   (oid,'lighting','{"en":"Broken lighting","hi":"खराब रोशनी","kn":"ಕೆಟ್ಟ ದೀಪ"}',4,'electrical'),
   (oid,'drainage','{"en":"Drainage problem","hi":"नाली की समस्या","kn":"ಚರಂಡಿ ಸಮಸ್ಯೆ"}',6,'moisture'),
   (oid,'other','{"en":"Other","hi":"अन्य","kn":"ಇತರೆ"}',3,null);
  return oid; end $$;

create or replace function public.join_organization(p_code text) returns uuid
language plpgsql security definer set search_path=public as $$
declare oid uuid; begin
  if auth.uid() is null then raise exception 'not authenticated'; end if;
  select id into oid from organizations where invite_code=p_code;
  if oid is null then raise exception 'invalid invite code'; end if;
  insert into memberships(organization_id,user_id,role) values (oid,auth.uid(),'reporter') on conflict do nothing;
  return oid; end $$;
revoke all on function public.create_organization(text,org_type) from public, anon;
revoke all on function public.join_organization(text) from public, anon;
grant execute on function public.create_organization(text,org_type) to authenticated;
grant execute on function public.join_organization(text) to authenticated;

-- Storage: first path segment must be the organization id.
insert into storage.buckets(id,name,public) values ('evidence','evidence',false),('documents','documents',false) on conflict do nothing;
create policy ev_obj_read on storage.objects for select using (bucket_id in ('evidence','documents') and is_member(((storage.foldername(name))[1])::uuid));
create policy ev_obj_write on storage.objects for insert with check (bucket_id='evidence' and is_member(((storage.foldername(name))[1])::uuid));
create policy doc_obj_write on storage.objects for insert with check (bucket_id='documents' and is_admin(((storage.foldername(name))[1])::uuid));
create policy doc_obj_delete on storage.objects for delete using (bucket_id='documents' and is_admin(((storage.foldername(name))[1])::uuid));

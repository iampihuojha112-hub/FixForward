-- 006: resolution summary (visible to the reporter) and a "selected model" marker.
alter table reports add column resolution_summary text check (resolution_summary is null or length(resolution_summary) <= 2000);

drop trigger audit on reports;
create trigger audit after update on reports for each row
  when (old.status is distinct from new.status or old.priority is distinct from new.priority
        or old.priority_override_reason is distinct from new.priority_override_reason
        or old.resolution_summary is distinct from new.resolution_summary)
  execute function audit_row();

alter table model_registry add column is_selected boolean not null default false;
create unique index model_registry_one_selected on model_registry(organization_id) where is_selected;

create or replace function public.select_model(p_org uuid, p_model uuid) returns void
language plpgsql security definer set search_path=public as $$
begin
  if not is_admin(p_org) then raise exception 'administrator role required' using errcode='42501'; end if;
  if not exists(select 1 from model_registry where id=p_model and organization_id=p_org) then raise exception 'model not found in this organization'; end if;
  update model_registry set is_selected=false where organization_id=p_org and is_selected;
  update model_registry set is_selected=true where id=p_model;
end $$;
grant execute on function public.select_model(uuid,uuid) to authenticated;
revoke execute on function public.select_model(uuid,uuid) from anon, public;

-- Notifications and status history are created by the database itself so reporters never need
-- write access to other users' notifications (and no service-role key is needed in the backend).
create or replace function public.on_report_insert() returns trigger
language plpgsql security definer set search_path=public as $$
begin
  insert into status_history(organization_id,report_id,from_status,to_status,changed_by)
    values (new.organization_id,new.id,null,new.status,new.reporter_id);
  insert into notifications(organization_id,user_id,kind,title,body,report_id)
    select new.organization_id,m.user_id,
           case when new.priority in ('high','critical') then 'high_attention' else 'new_report' end,
           new.title, 'A new report was submitted.', new.id
    from memberships m where m.organization_id=new.organization_id and m.role='admin';
  insert into notifications(organization_id,user_id,kind,title,body,report_id)
    values (new.organization_id,new.reporter_id,'report_received',new.title,'We received your report.',new.id);
  return new; end $$;
create trigger trg_report_insert after insert on reports for each row execute function public.on_report_insert();

create or replace function public.on_report_status() returns trigger
language plpgsql security definer set search_path=public as $$
begin
  if new.status is distinct from old.status then
    new.updated_at := now();
    if new.status in ('resolved','verified') and new.resolved_at is null then new.resolved_at := now(); end if;
    if new.status = 'reopened' then new.resolved_at := null; end if;
    insert into status_history(organization_id,report_id,from_status,to_status,changed_by)
      values (new.organization_id,new.id,old.status,new.status,auth.uid());
    insert into notifications(organization_id,user_id,kind,title,body,report_id)
      values (new.organization_id,new.reporter_id,'status_'||new.status::text,new.title,
              'Status changed to '||new.status::text,new.id);
  end if;
  return new; end $$;
create trigger trg_report_status before update on reports for each row execute function public.on_report_status();
-- NOTE: status_history/notifications inserts above run as the function owner (SECURITY DEFINER).

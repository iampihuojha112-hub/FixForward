-- Behaviour tests for migration 006 (real PostgreSQL, Supabase stand-in for auth). Everything is rolled back.
begin;
create function public.t_ok(name text, cond boolean) returns void language plpgsql as $$ begin if cond is not true then raise exception 'FAIL: %', name; end if; raise notice 'PASS: %', name; end $$;
create function public.t_login(u uuid) returns void language plpgsql as $$ begin perform set_config('request.jwt.claims', json_build_object('sub',u,'role','authenticated')::text, true); execute 'set local role authenticated'; end $$;
create function public.t_root() returns void language plpgsql as $$ begin execute 'reset role'; perform set_config('request.jwt.claims','',true); end $$;
create function public.t_fails(sql text) returns boolean language plpgsql as $$ begin execute sql; return false; exception when others then return true; end $$;
create function public.t_affected(sql text) returns int language plpgsql as $$ declare n int; begin execute sql; get diagnostics n = row_count; return n; end $$;
create function public.t_count(sql text) returns int language plpgsql as $$ declare n int; begin execute 'select count(*) from ('||sql||') x' into n; return n; end $$;

insert into auth.users(id,email) values ('00000000-0000-0000-0000-0000000000a1','a@t.io'),('00000000-0000-0000-0000-0000000000a2','r@t.io'),('00000000-0000-0000-0000-0000000000b1','b@t.io');
insert into organizations(id,name,org_type) values ('a0000000-0000-0000-0000-000000000001','Org A','corporate'),('b0000000-0000-0000-0000-000000000001','Org B','corporate');
insert into memberships(organization_id,user_id,role) values ('a0000000-0000-0000-0000-000000000001','00000000-0000-0000-0000-0000000000a1','admin'),('a0000000-0000-0000-0000-000000000001','00000000-0000-0000-0000-0000000000a2','reporter'),('b0000000-0000-0000-0000-000000000001','00000000-0000-0000-0000-0000000000b1','admin');
insert into reports(id,organization_id,reporter_id,title,description) values ('e1000000-0000-0000-0000-000000000001','a0000000-0000-0000-0000-000000000001','00000000-0000-0000-0000-0000000000a2','Leak','Water on floor');
insert into model_registry(id,organization_id,architecture,version) values ('f1000000-0000-0000-0000-000000000001','a0000000-0000-0000-0000-000000000001','yolov8n.pt','v1'),('f2000000-0000-0000-0000-000000000002','a0000000-0000-0000-0000-000000000001','fasterrcnn','v1'),('f3000000-0000-0000-0000-000000000003','b0000000-0000-0000-0000-000000000001','yolov8n.pt','v1');

-- resolution summary
select t_login('00000000-0000-0000-0000-0000000000a2');
select t_ok('reporter cannot write resolution summary', t_affected($$update reports set resolution_summary='I fixed it myself'$$)=0);
select t_root();
select t_login('00000000-0000-0000-0000-0000000000a1');
update reports set resolution_summary='Pipe joint replaced and sealed', status='resolved' where id='e1000000-0000-0000-0000-000000000001';
select t_ok('over-long summary rejected', t_fails($$update reports set resolution_summary=repeat('x',2001)$$));
select t_root();
select t_login('00000000-0000-0000-0000-0000000000a2');
select t_ok('reporter can read the summary of their own report', (select resolution_summary from reports where id='e1000000-0000-0000-0000-000000000001')='Pipe joint replaced and sealed');
select t_root();
select t_ok('changing only the summary is audited', (select count(*) from audit_logs where entity='reports' and detail->'after'->>'resolution_summary'='Pipe joint replaced and sealed')>=1);
select t_login('00000000-0000-0000-0000-0000000000a1');
update reports set resolution_summary='Pipe joint replaced, sealed and pressure tested' where id='e1000000-0000-0000-0000-000000000001';
select t_root();
select t_ok('summary-only edit creates its own audit row', (select count(*) from audit_logs where entity='reports' and detail->'before'->>'resolution_summary'='Pipe joint replaced and sealed' and detail->'after'->>'status'='resolved')=1);

-- selected model
select t_login('00000000-0000-0000-0000-0000000000a1');
select select_model('a0000000-0000-0000-0000-000000000001','f1000000-0000-0000-0000-000000000001');
select select_model('a0000000-0000-0000-0000-000000000001','f2000000-0000-0000-0000-000000000002');
select t_ok('only one model is selected per organization', t_count('select 1 from model_registry where is_selected')=1 and (select is_selected from model_registry where id='f2000000-0000-0000-0000-000000000002'));
select t_ok('cannot select another organization''s model', t_fails($$select select_model('a0000000-0000-0000-0000-000000000001','f3000000-0000-0000-0000-000000000003')$$));
select t_root();
select t_login('00000000-0000-0000-0000-0000000000a2');
select t_ok('reporter cannot select a model', t_fails($$select select_model('a0000000-0000-0000-0000-000000000001','f1000000-0000-0000-0000-000000000001')$$));
select t_root();
select t_login('00000000-0000-0000-0000-0000000000b1');
select t_ok('admin B cannot select in org A', t_fails($$select select_model('a0000000-0000-0000-0000-000000000001','f1000000-0000-0000-0000-000000000001')$$));
select t_ok('admin B sees no org A models', t_count('select 1 from model_registry where organization_id=''a0000000-0000-0000-0000-000000000001''')=0);
select t_root();
select t_ok('second selected row is rejected by the unique index', t_fails($$update model_registry set is_selected=true where id='f1000000-0000-0000-0000-000000000001'$$));
rollback;

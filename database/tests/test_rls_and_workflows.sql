-- Behavioural tests on real Postgres + pgvector (Supabase stand-in for auth/storage). Everything is rolled back.
begin;
create function public.t_ok(name text, cond boolean) returns void language plpgsql as
$$ begin if cond is not true then raise exception 'FAIL: %', name; end if; raise notice 'PASS: %', name; end $$;
create function public.t_login(u uuid) returns void language plpgsql as
$$ begin perform set_config('request.jwt.claims', json_build_object('sub',u,'role','authenticated')::text, true); execute 'set local role authenticated'; end $$;
create function public.t_root() returns void language plpgsql as $$ begin execute 'reset role'; perform set_config('request.jwt.claims','',true); end $$;
create function public.t_anon() returns void language plpgsql as $$ begin perform set_config('request.jwt.claims','',true); execute 'set local role anon'; end $$;
create function public.t_fails(sql text) returns boolean language plpgsql as
$$ begin execute sql; return false; exception when others then return true; end $$;
create function public.t_affected(sql text) returns int language plpgsql as $$ declare n int; begin execute sql; get diagnostics n = row_count; return n; end $$;
create function public.t_count(sql text) returns int language plpgsql as $$ declare n int; begin execute 'select count(*) from ('||sql||') x' into n; return n; end $$;

-- fixtures (as superuser; RLS bypassed)
insert into auth.users(id,email) values
 ('00000000-0000-0000-0000-0000000000a1','adminA@t.io'),('00000000-0000-0000-0000-0000000000a2','repA1@t.io'),('00000000-0000-0000-0000-0000000000a3','repA2@t.io'),
 ('00000000-0000-0000-0000-0000000000b1','adminB@t.io'),('00000000-0000-0000-0000-0000000000b2','repB@t.io'),('00000000-0000-0000-0000-0000000000c1','newbie@t.io');
select t_ok('profile auto-created on sign-up', (select count(*) from profiles)=6);
insert into organizations(id,name,org_type,invite_code) values ('a0000000-0000-0000-0000-000000000001','Org A','corporate','codeA'),('b0000000-0000-0000-0000-000000000001','Org B','healthcare','codeB');
insert into memberships(organization_id,user_id,role) values
 ('a0000000-0000-0000-0000-000000000001','00000000-0000-0000-0000-0000000000a1','admin'),
 ('a0000000-0000-0000-0000-000000000001','00000000-0000-0000-0000-0000000000a2','reporter'),
 ('a0000000-0000-0000-0000-000000000001','00000000-0000-0000-0000-0000000000a3','reporter'),
 ('b0000000-0000-0000-0000-000000000001','00000000-0000-0000-0000-0000000000b1','admin'),
 ('b0000000-0000-0000-0000-000000000001','00000000-0000-0000-0000-0000000000b2','reporter');
insert into categories(id,organization_id,key,weight) values ('ca000000-0000-0000-0000-000000000001','a0000000-0000-0000-0000-000000000001','leak',8),('cb000000-0000-0000-0000-000000000001','b0000000-0000-0000-0000-000000000001','leak',8);
insert into locations(id,organization_id,name) values ('1a000000-0000-0000-0000-000000000001','a0000000-0000-0000-0000-000000000001','Block A'),('1b000000-0000-0000-0000-000000000001','b0000000-0000-0000-0000-000000000001','Ward 1');
insert into assignees(id,organization_id,name) values ('5a000000-0000-0000-0000-000000000001','a0000000-0000-0000-0000-000000000001','Plumbing team');
select t_ok('audit rows exist for fixtures? (memberships insert audited)', (select count(*) from audit_logs where entity='memberships')>=5);

-- reporter A1 submits a report (through RLS)
select t_login('00000000-0000-0000-0000-0000000000a2');
insert into reports(id,organization_id,reporter_id,title,description,category_id,location_id) values ('e1000000-0000-0000-0000-000000000001','a0000000-0000-0000-0000-000000000001','00000000-0000-0000-0000-0000000000a2','Leak','Water on floor','ca000000-0000-0000-0000-000000000001','1a000000-0000-0000-0000-000000000001');
select t_ok('reporter sees own report', t_count('select 1 from reports')=1);
select t_ok('reporter cannot file for another user', t_fails($$insert into reports(organization_id,reporter_id,title,description) values ('a0000000-0000-0000-0000-000000000001','00000000-0000-0000-0000-0000000000a3','x1x','xxxxx')$$));
select t_ok('reporter cannot file into another org', t_fails($$insert into reports(organization_id,reporter_id,title,description) values ('b0000000-0000-0000-0000-000000000001','00000000-0000-0000-0000-0000000000a2','x1x','xxxxx')$$));
select t_ok('report cannot use another org category', t_fails($$insert into reports(organization_id,reporter_id,title,description,category_id) values ('a0000000-0000-0000-0000-000000000001','00000000-0000-0000-0000-0000000000a2','x1x','xxxxx','cb000000-0000-0000-0000-000000000001')$$));
select t_ok('report cannot use another org location', t_fails($$insert into reports(organization_id,reporter_id,title,description,location_id) values ('a0000000-0000-0000-0000-000000000001','00000000-0000-0000-0000-0000000000a2','x1x','xxxxx','1b000000-0000-0000-0000-000000000001')$$));
select t_ok('latitude without longitude is rejected', t_fails($$insert into reports(organization_id,reporter_id,title,description,latitude) values ('a0000000-0000-0000-0000-000000000001','00000000-0000-0000-0000-0000000000a2','x1x','xxxxx',12.9)$$));
select t_ok('reporter cannot update report status directly', t_affected('update reports set status=''resolved''')=0);
select t_ok('reporter cannot read admin-only tables', t_count('select 1 from assignees')=0 and t_count('select 1 from audit_logs')=0 and t_count('select 1 from risk_alerts')=0 and t_count('select 1 from model_registry')=0);
select t_ok('reporter cannot promote self', t_affected('update memberships set role=''admin''')=0);
select t_ok('reporter cannot add membership', t_fails($$insert into memberships(organization_id,user_id,role) values ('b0000000-0000-0000-0000-000000000001','00000000-0000-0000-0000-0000000000a2','admin')$$));
select t_ok('reporter cannot list members (org_members)', t_count('select * from org_members(''a0000000-0000-0000-0000-000000000001'')')=0);
select t_ok('reporter sees only own org', t_count('select 1 from organizations')=1);
select t_ok('reporter can read own org categories', t_count('select 1 from categories')=1);
select t_root();

select t_ok('trigger: status history created', (select count(*) from status_history where report_id='e1000000-0000-0000-0000-000000000001')=1);
select t_ok('trigger: admin A notified', (select count(*) from notifications where user_id='00000000-0000-0000-0000-0000000000a1')=1);
select t_ok('trigger: reporter notified of receipt', (select count(*) from notifications where user_id='00000000-0000-0000-0000-0000000000a2' and kind='report_received')=1);
select t_ok('trigger: admin B NOT notified', (select count(*) from notifications where user_id='00000000-0000-0000-0000-0000000000b1')=0);

-- other reporter and other org admin
select t_login('00000000-0000-0000-0000-0000000000a3');
select t_ok('reporter A2 cannot see A1 report', t_count('select 1 from reports')=0);
select t_ok('reporter A2 cannot see A1 notifications', t_count('select 1 from notifications')=0);
select t_root();
select t_login('00000000-0000-0000-0000-0000000000b1');
select t_ok('admin B sees no A reports', t_count('select 1 from reports')=0);
select t_ok('admin B sees no A locations/categories/assignees', t_count('select 1 from locations where organization_id=''a0000000-0000-0000-0000-000000000001''')=0 and t_count('select 1 from assignees where organization_id=''a0000000-0000-0000-0000-000000000001''')=0);
select t_ok('admin B cannot read A audit log', t_count('select 1 from audit_logs where organization_id=''a0000000-0000-0000-0000-000000000001''')=0);
select t_ok('admin B cannot update A report', t_affected('update reports set status=''resolved''')=0);
select t_ok('admin B cannot list A members', t_count('select * from org_members(''a0000000-0000-0000-0000-000000000001'')')=0);
select t_ok('admin B cannot change A roles', t_fails($$select set_member_role('a0000000-0000-0000-0000-000000000001','00000000-0000-0000-0000-0000000000a2','admin')$$));
select t_ok('admin B cannot assign A work', t_fails($$insert into assignments(organization_id,report_id,assignee_id) values ('b0000000-0000-0000-0000-000000000001','e1000000-0000-0000-0000-000000000001','5a000000-0000-0000-0000-000000000001')$$));
select t_root();

-- admin A workflow
select t_login('00000000-0000-0000-0000-0000000000a1');
select t_ok('admin A sees the report', t_count('select 1 from reports')=1);
update reports set status='under_review' where id='e1000000-0000-0000-0000-000000000001';
insert into assignments(organization_id,report_id,assignee_id,assigned_by) values ('a0000000-0000-0000-0000-000000000001','e1000000-0000-0000-0000-000000000001','5a000000-0000-0000-0000-000000000001','00000000-0000-0000-0000-0000000000a1');
update reports set priority='critical', priority_override_reason='fire risk' where id='e1000000-0000-0000-0000-000000000001';
select t_ok('admin sees org members with emails', t_count('select * from org_members(''a0000000-0000-0000-0000-000000000001'')')=3);
select t_ok('last admin cannot be demoted', t_fails($$select set_member_role('a0000000-0000-0000-0000-000000000001','00000000-0000-0000-0000-0000000000a1','reporter')$$));
select t_ok('last admin cannot be removed', t_fails($$select remove_member('a0000000-0000-0000-0000-000000000001','00000000-0000-0000-0000-0000000000a1')$$));
insert into report_comments(organization_id,report_id,author_id,kind,body) values ('a0000000-0000-0000-0000-000000000001','e1000000-0000-0000-0000-000000000001','00000000-0000-0000-0000-0000000000a1','info_request','Which floor?');
update reports set status='info_requested' where id='e1000000-0000-0000-0000-000000000001';
select t_root();
select t_ok('reporter notified of status changes', (select count(*) from notifications where user_id='00000000-0000-0000-0000-0000000000a2' and kind='status_under_review')=1 and (select count(*) from notifications where user_id='00000000-0000-0000-0000-0000000000a2' and kind='status_info_requested')=1);
select t_ok('audit: status + priority changes + assignment logged with actor', (select count(*) from audit_logs where entity='reports' and actor_id='00000000-0000-0000-0000-0000000000a1')=3 and (select count(*) from audit_logs where entity='assignments')=1);
select t_ok('audit: override reason captured', (select count(*) from audit_logs where entity='reports' and detail->'before'->>'priority'='medium' and detail->'after'->>'priority'='critical' and detail->'after'->>'priority_override_reason'='fire risk')=1);

-- reporter responds / reopen rules
select t_login('00000000-0000-0000-0000-0000000000a3');
select t_ok('other reporter cannot respond', t_fails($$select reporter_respond('e1000000-0000-0000-0000-000000000001','hi')$$));
select t_root();
select t_login('00000000-0000-0000-0000-0000000000a2');
select t_ok('reporter cannot reopen unresolved report', t_fails($$select reporter_reopen('e1000000-0000-0000-0000-000000000001','still broken')$$));
select reporter_respond('e1000000-0000-0000-0000-000000000001','Second floor');
select t_ok('reporter sees comments on own report', t_count('select 1 from report_comments')=2);
select t_ok('reporter cannot forge admin comments', t_fails($$insert into report_comments(organization_id,report_id,author_id,kind,body) values ('a0000000-0000-0000-0000-000000000001','e1000000-0000-0000-0000-000000000001','00000000-0000-0000-0000-0000000000a2','info_request','x')$$));
select t_root();
select t_ok('respond moved report to under_review and admin was notified', (select status from reports where id='e1000000-0000-0000-0000-000000000001')='under_review' and (select count(*) from notifications where user_id='00000000-0000-0000-0000-0000000000a1' and kind='reporter_under_review')=1);
update reports set status='resolved' where id='e1000000-0000-0000-0000-000000000001';
select t_login('00000000-0000-0000-0000-0000000000a2');
select reporter_reopen('e1000000-0000-0000-0000-000000000001','Leak is back');
select t_root();
select t_ok('reopen worked, resolved_at cleared, admin notified', (select status from reports where id='e1000000-0000-0000-0000-000000000001')='reopened' and (select resolved_at from reports where id='e1000000-0000-0000-0000-000000000001') is null and (select count(*) from notifications where kind='reporter_reopened')=1);
select t_anon();
select t_ok('anonymous cannot call reporter_reopen', (select t_fails($$select reporter_reopen('e1000000-0000-0000-0000-000000000001','x y z')$$)));
select t_root();

-- onboarding functions
select t_login('00000000-0000-0000-0000-0000000000c1');
select join_organization('codeA');
select t_ok('join creates a REPORTER membership', (select role from memberships where user_id='00000000-0000-0000-0000-0000000000c1')='reporter');
select t_ok('bad invite code rejected', t_fails($$select join_organization('nope')$$));
select create_organization('New Org','industrial');
select t_ok('create_organization makes me admin with 7 default categories', (select count(*) from memberships where user_id='00000000-0000-0000-0000-0000000000c1' and role='admin')=1 and t_count('select 1 from categories c join organizations o on o.id=c.organization_id where o.name=''New Org''')=7);
select t_root();
select t_anon();
select t_ok('anonymous cannot create orgs', (select t_fails($$select create_organization('Evil','corporate')$$)));
select t_root();

-- detections, risk alerts, vector search
select t_login('00000000-0000-0000-0000-0000000000a2');
insert into detections(organization_id,report_id,model_version,results) values ('a0000000-0000-0000-0000-000000000001','e1000000-0000-0000-0000-000000000001','v1','[]');
select t_ok('reporter can see own CV results', t_count('select 1 from detections')=1);
select t_root();
select t_login('00000000-0000-0000-0000-0000000000a3');
select t_ok('other reporter cannot see CV results', t_count('select 1 from detections')=0);
select t_ok('other reporter cannot add CV results to someone elses report', t_fails($$insert into detections(organization_id,report_id,model_version,results) values ('a0000000-0000-0000-0000-000000000001','e1000000-0000-0000-0000-000000000001','v','[]')$$));
select t_root();
insert into risk_alerts(organization_id,group_key,window_days,report_ids,categories,explanation) values ('a0000000-0000-0000-0000-000000000001','g',60,array['e1000000-0000-0000-0000-000000000001']::uuid[],array['leak'],'pattern');
select t_ok('risk alert notifies admins', (select count(*) from notifications where kind='risk_alert' and user_id='00000000-0000-0000-0000-0000000000a1')=1);
select t_ok('cross-org duplicate candidate rejected', t_fails($$insert into duplicate_candidates(organization_id,report_id,other_report_id,score,method) values ('b0000000-0000-0000-0000-000000000001','e1000000-0000-0000-0000-000000000001','e1000000-0000-0000-0000-000000000001',0.9,'m')$$));
insert into documents(id,organization_id,title,status) values ('d1000000-0000-0000-0000-000000000001','a0000000-0000-0000-0000-000000000001','Manual.pdf','indexed');
insert into document_chunks(organization_id,document_id,chunk_index,page,content,embedding) values ('a0000000-0000-0000-0000-000000000001','d1000000-0000-0000-0000-000000000001',0,3,'wall moisture repair procedure', array_fill(0.1::real, array[384])::vector);
select t_login('00000000-0000-0000-0000-0000000000a1');
select t_ok('admin A retrieves own chunk', t_count('select * from match_chunks(''a0000000-0000-0000-0000-000000000001'', array_fill(0.1::real, array[384])::vector, ''moisture'', 5)')=1);
select t_ok('admin A cannot read chunks as org B', t_count('select * from match_chunks(''b0000000-0000-0000-0000-000000000001'', array_fill(0.1::real, array[384])::vector, ''moisture'', 5)')=0);
select t_root();
select t_login('00000000-0000-0000-0000-0000000000b1');
select t_ok('admin B cannot retrieve A chunks', t_count('select * from match_chunks(''a0000000-0000-0000-0000-000000000001'', array_fill(0.1::real, array[384])::vector, ''moisture'', 5)')=0);
select t_root();
select t_login('00000000-0000-0000-0000-0000000000a2');
select t_ok('reporter cannot retrieve chunks', t_count('select * from match_chunks(''a0000000-0000-0000-0000-000000000001'', array_fill(0.1::real, array[384])::vector, ''moisture'', 5)')=0);
select t_ok('reporter cannot read documents', t_count('select 1 from documents')=0 and t_count('select 1 from document_chunks')=0);
select t_root();

-- storage rules
insert into reports(id,organization_id,reporter_id,title,description) values ('e2000000-0000-0000-0000-000000000002','a0000000-0000-0000-0000-000000000001','00000000-0000-0000-0000-0000000000a3','Other','Other desc');
insert into storage.objects(bucket_id,name) values
 ('evidence','a0000000-0000-0000-0000-000000000001/e1000000-0000-0000-0000-000000000001/p1.png'),
 ('evidence','a0000000-0000-0000-0000-000000000001/e2000000-0000-0000-0000-000000000002/p2.png'),
 ('documents','a0000000-0000-0000-0000-000000000001/manual.pdf');
select t_login('00000000-0000-0000-0000-0000000000a2');
select t_ok('reporter reads only own report photos, no documents', t_count('select 1 from storage.objects')=1);
select t_ok('reporter cannot upload to another report', t_fails($$insert into storage.objects(bucket_id,name) values ('evidence','a0000000-0000-0000-0000-000000000001/e2000000-0000-0000-0000-000000000002/evil.png')$$));
select t_ok('reporter cannot upload documents', t_fails($$insert into storage.objects(bucket_id,name) values ('documents','a0000000-0000-0000-0000-000000000001/evil.pdf')$$));
insert into storage.objects(bucket_id,name) values ('evidence','a0000000-0000-0000-0000-000000000001/e1000000-0000-0000-0000-000000000001/p1b.png');
select t_root();
select t_login('00000000-0000-0000-0000-0000000000a1');
select t_ok('admin A reads all org files incl. documents', t_count('select 1 from storage.objects')=4);
select t_root();
select t_login('00000000-0000-0000-0000-0000000000b1');
select t_ok('admin B reads none of A files', t_count('select 1 from storage.objects')=0);
select t_ok('admin B cannot upload into A folder', t_fails($$insert into storage.objects(bucket_id,name) values ('evidence','a0000000-0000-0000-0000-000000000001/e1000000-0000-0000-0000-000000000001/evil.png')$$));
select t_root();
rollback;

-- Retrieval helpers. SECURITY INVOKER: RLS still applies, so only admins of p_org get rows.
create or replace function public.match_chunks(p_org uuid, p_query vector(384), p_text text, p_k int default 6)
returns table(id uuid, document_id uuid, title text, page int, section text, content text, vscore real, kscore real)
language sql stable security invoker as $$
  select c.id, c.document_id, d.title, c.page, c.section, c.content,
         (1 - (c.embedding <=> p_query))::real,
         ts_rank(c.tsv, plainto_tsquery('simple', p_text))::real
  from document_chunks c join documents d on d.id=c.document_id
  where c.organization_id=p_org and d.status='indexed'
  order by c.embedding <=> p_query asc
  limit greatest(p_k*4, 20) $$;

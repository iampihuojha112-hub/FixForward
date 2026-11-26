"use client";
import Link from "next/link";
import { useState } from "react";
import { useTranslations } from "next-intl";
import { useOrg } from "@/lib/session";
import { useApi } from "@/lib/useApi";
import { Async } from "@/components/State";
import { PriorityBadge, StatusBadge } from "@/components/Badges";
import Filters, { EMPTY, FilterState, toQuery } from "@/components/Filters";

const PAGE = 15;
export default function AllReports() {
  const t = useTranslations(); const { orgId } = useOrg(); const [f, setF] = useState<FilterState>(EMPTY); const [q, setQ] = useState(""); const [sort, setSort] = useState("created_at.desc"); const [page, setPage] = useState(0);
  const qs = toQuery(f); qs.set("sort", sort); qs.set("limit", String(PAGE)); qs.set("offset", String(page * PAGE)); if (q) qs.set("q", q);
  const { data, loading, error } = useApi<any[]>(`/api/orgs/${orgId}/reports?${qs}`);
  return (
    <div className="space-y-6">
      <h1 className="text-3xl font-bold">{t("app.allReports")}</h1>
      <Filters value={f} onChange={x => { setF(x); setPage(0); }} />
      <div className="flex flex-wrap gap-3">
        <input className="input !w-64" aria-label={t("common.search")} placeholder={t("common.search")} value={q} onChange={e => { setQ(e.target.value); setPage(0); }} />
        <select className="input !w-auto" aria-label={t("ui.sort")} value={sort} onChange={e => setSort(e.target.value)}><option value="created_at.desc">↓ {t("ui.dateTo")}</option><option value="created_at.asc">↑ {t("ui.dateFrom")}</option><option value="priority_score.desc">↓ {t("ui.priorityLabel")}</option></select></div>
      <Async loading={loading} error={error} empty={!data?.length}>
        <table className="w-full text-left text-sm"><thead className="text-paper/60"><tr><th className="py-2">{t("form.title")}</th><th>{t("ui.priorityLabel")}</th><th>{t("ui.statusLabel")}</th><th>{t("ui.dateFrom")}</th></tr></thead>
          <tbody>{data?.map(r => <tr key={r.id} className="border-t border-white/10 hover:bg-white/5"><td className="py-3"><Link className="font-semibold hover:text-lime" href={`/app/reports/${r.id}`}>{r.title}</Link></td>
            <td><PriorityBadge value={r.priority} /> <span className="text-paper/50">{r.priority_score}</span></td><td><StatusBadge value={r.status} /></td><td className="text-paper/60">{r.created_at.slice(0, 10)}</td></tr>)}</tbody></table>
      </Async>
      <div className="flex gap-3"><button className="btn btn-ghost" disabled={page === 0} onClick={() => setPage(page - 1)}>{t("common.prev")}</button>
        <button className="btn btn-ghost" disabled={(data?.length ?? 0) < PAGE} onClick={() => setPage(page + 1)}>{t("common.next")}</button></div>
    </div>
  );
}

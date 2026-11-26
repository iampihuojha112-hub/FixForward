"use client";
import Link from "next/link";
import { useState } from "react";
import { useTranslations } from "next-intl";
import { useOrg } from "@/lib/session";
import { useApi } from "@/lib/useApi";
import { Async } from "@/components/State";
import { PriorityBadge, StatusBadge } from "@/components/Badges";

const PAGE = 25;
export default function Assignments() {
  const t = useTranslations(); const { orgId } = useOrg(); const [page, setPage] = useState(0);
  const { data, loading, error } = useApi<any[]>(`/api/orgs/${orgId}/assignments?limit=${PAGE}&offset=${page * PAGE}`);
  return (
    <div className="space-y-6"><h1 className="text-3xl font-bold">{t("ui.assignments")}</h1>
      <Async loading={loading} error={error} empty={!data?.length}>
        <table className="w-full text-left text-sm"><thead className="text-paper/60"><tr><th className="py-2">{t("ui.report")}</th><th>{t("ui.assignee")}</th><th>{t("ui.statusLabel")}</th><th>{t("ui.priorityLabel")}</th><th>{t("ui.dateFrom")}</th></tr></thead>
          <tbody>{data?.map(a => <tr key={a.id} className="border-t border-white/10"><td className="py-3"><Link className="font-semibold hover:text-lime" href={`/app/reports/${a.report_id}`}>{a.reports?.title}</Link></td>
            <td>{a.assignees?.name}</td><td>{a.reports && <StatusBadge value={a.reports.status} />}</td><td>{a.reports && <PriorityBadge value={a.reports.priority} />}</td><td className="text-paper/60">{a.created_at.slice(0, 10)}</td></tr>)}</tbody></table></Async>
      <div className="flex gap-3"><button className="btn btn-ghost" disabled={page === 0} onClick={() => setPage(page - 1)}>{t("common.prev")}</button><button className="btn btn-ghost" disabled={(data?.length ?? 0) < PAGE} onClick={() => setPage(page + 1)}>{t("common.next")}</button></div></div>
  );
}

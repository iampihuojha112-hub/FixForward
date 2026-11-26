"use client";
import { useState } from "react";
import { useTranslations } from "next-intl";
import { useOrg } from "@/lib/session";
import { useApi } from "@/lib/useApi";
import { Async } from "@/components/State";

const PAGE = 30; const ENTITIES = ["reports", "assignments", "memberships", "categories", "locations", "documents", "risk_alerts", "duplicate_candidates", "organizations", "model_registry"];
export default function Audit() {
  const t = useTranslations(); const { orgId } = useOrg(); const [page, setPage] = useState(0); const [entity, setEntity] = useState("");
  const { data, loading, error } = useApi<any[]>(`/api/orgs/${orgId}/audit?limit=${PAGE}&offset=${page * PAGE}${entity ? `&entity=${entity}` : ""}`);
  const summary = (d: any) => { const a = d?.after ?? d ?? {}; return [a.status && `status=${a.status}`, a.priority && `priority=${a.priority}`, a.role && `role=${a.role}`, a.title && a.title, a.name && a.name, a.key && a.key, a.priority_override_reason && `“${a.priority_override_reason}”`].filter(Boolean).join(" · "); };
  return (
    <div className="space-y-6"><h1 className="text-3xl font-bold">{t("ui.audit")}</h1>
      <select className="input !w-auto" aria-label={t("ui.entity")} value={entity} onChange={e => { setEntity(e.target.value); setPage(0); }}><option value="">{t("ui.all")}</option>{ENTITIES.map(e => <option key={e}>{e}</option>)}</select>
      <Async loading={loading} error={error} empty={!data?.length}>
        <div className="overflow-x-auto"><table className="w-full text-left text-sm"><thead className="text-paper/60"><tr><th className="py-2">{t("ui.when")}</th><th>{t("ui.actor")}</th><th>{t("ui.action")}</th><th>{t("ui.entity")}</th><th>{t("ui.details")}</th></tr></thead>
          <tbody>{data?.map(a => <tr key={a.id} className="border-t border-white/10 align-top"><td className="py-2 whitespace-nowrap text-paper/60">{a.created_at.slice(0, 16).replace("T", " ")}</td>
            <td>{a.actor_id ? a.actor_id.slice(0, 8) : t("ui.system")}</td><td>{a.action}</td><td>{a.entity}</td><td className="text-paper/80">{summary(a.detail)}</td></tr>)}</tbody></table></div></Async>
      <div className="flex gap-3"><button className="btn btn-ghost" disabled={page === 0} onClick={() => setPage(page - 1)}>{t("common.prev")}</button><button className="btn btn-ghost" disabled={(data?.length ?? 0) < PAGE} onClick={() => setPage(page + 1)}>{t("common.next")}</button></div></div>
  );
}

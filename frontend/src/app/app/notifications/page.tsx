"use client";
import Link from "next/link";
import { useTranslations } from "next-intl";
import { useOrg } from "@/lib/session";
import { useApi } from "@/lib/useApi";
import { api } from "@/lib/api";
import { notifText } from "@/lib/notif";
import { Async } from "@/components/State";

export default function Notifications() {
  const t = useTranslations(); const ts = useTranslations("status"); const { orgId } = useOrg();
  const { data, loading, error, reload } = useApi<any[]>(`/api/orgs/${orgId}/notifications`);
  return (
    <div className="max-w-3xl space-y-6">
      <div className="flex justify-between items-center"><h1 className="text-3xl font-bold">{t("app.notifications")}</h1>
        <button className="btn btn-ghost" onClick={async () => { await api(`/api/orgs/${orgId}/notifications/read`, { method: "POST" }); reload(); }}>{t("ui.markRead")}</button></div>
      <Async loading={loading} error={error} empty={!data?.length}>
        <ul className="divide-y divide-white/10">{data?.map(n => (
          <li key={n.id} className={`py-3 ${n.read_at ? "text-paper/60" : ""}`}>
            {n.report_id ? <Link href={`/app/reports/${n.report_id}`} className="font-semibold hover:text-lime">{n.title}</Link> : <span className="font-semibold">{n.title}</span>}
            <p className="text-sm">{notifText(t as any, (k) => ts(k as any), n)} <span className="text-xs text-paper/40">{n.created_at.slice(0, 16).replace("T", " ")}</span></p></li>))}</ul>
      </Async>
    </div>
  );
}

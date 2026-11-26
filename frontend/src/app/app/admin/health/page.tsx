"use client";
import { useTranslations } from "next-intl";
import { useOrg } from "@/lib/session";
import { useApi } from "@/lib/useApi";
import { Async } from "@/components/State";

const COLOR: Record<string, string> = { healthy: "text-green-400", degraded: "text-amber2", unavailable: "text-red-400", not_configured: "text-paper/60" };
export default function Health() {
  const t = useTranslations(); const { orgId } = useOrg(); const { data, loading, error, reload } = useApi<any>(`/api/orgs/${orgId}/health`);
  const label = (s: string) => s === "not_configured" ? t("common.notConfigured") : t(`common.${s}`);
  return (
    <div className="max-w-2xl space-y-6">
      <div className="flex justify-between"><h1 className="text-3xl font-bold">{t("app.health")}</h1><button className="btn btn-ghost" onClick={reload}>{t("ui.refresh")}</button></div>
      <Async loading={loading} error={error}><ul className="divide-y divide-white/10">{data && Object.entries(data.items).map(([k, v]: any) => (
        <li key={k} className="py-3 flex justify-between gap-4"><span><span>{t(`healthItems.${k}`)}</span>{data.notes[k] && <span className="block text-xs text-paper/60">{data.notes[k]}</span>}</span><span className={`font-semibold ${COLOR[v]}`}>{label(v)}</span></li>))}</ul></Async>
    </div>
  );
}

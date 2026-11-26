"use client";
import Link from "next/link";
import { useTranslations } from "next-intl";
import { useOrg } from "@/lib/session";
import { useApi } from "@/lib/useApi";
import { notifText } from "@/lib/notif";
import { Async, Stat } from "@/components/State";
import { PriorityBadge, StatusBadge } from "@/components/Badges";

export default function ReporterHome() {
  const t = useTranslations(); const ts = useTranslations("status"); const { orgId } = useOrg();
  const reports = useApi<any[]>(`/api/orgs/${orgId}/reports?limit=100`);
  const notes = useApi<any[]>(`/api/orgs/${orgId}/notifications`);
  const n = (s: string[]) => (reports.data ?? []).filter(r => s.includes(r.status)).length;
  const unread = (notes.data ?? []).filter(x => !x.read_at).length;
  return (
    <div className="space-y-10">
      <div className="flex flex-wrap justify-between gap-4 items-end"><h1 className="text-3xl font-bold">{t("app.myReports")}</h1>
        <Link href="/app/reporter/new" className="btn btn-accent">{t("app.newReport")}</Link></div>
      <Async loading={reports.loading} error={reports.error}>
        <div className="grid grid-cols-2 sm:grid-cols-5 gap-6">
          <Stat label={t("common.total")} value={reports.data?.length ?? 0} /><Stat label={t("status.submitted")} value={n(["submitted"])} />
          <Stat label={t("status.under_review")} value={n(["under_review", "info_requested"])} /><Stat label={t("status.in_progress")} value={n(["assigned", "in_progress", "reopened"])} />
          <Stat label={t("status.resolved")} value={n(["resolved", "verified"])} /></div>
        {!reports.data?.length ? <p className="text-paper/60">{t("common.empty")}</p> : (
          <ul className="divide-y divide-white/10">{reports.data.map(r => (
            <li key={r.id}><Link href={`/app/reports/${r.id}`} className="flex flex-wrap items-center justify-between gap-3 py-4 hover:bg-white/5 px-2">
              <span className="font-semibold">{r.title}</span><span className="flex items-center gap-4"><PriorityBadge value={r.priority} /><StatusBadge value={r.status} />
                <span className="text-xs text-paper/50">{r.created_at.slice(0, 10)}</span></span></Link></li>))}</ul>)}
      </Async>
      <section><div className="flex items-baseline gap-3"><h2 className="text-xl font-semibold">{t("ui.recent")}</h2>{unread > 0 && <span className="text-sm text-lime">{t("ui.unread", { n: unread })}</span>}</div>
        <Async loading={notes.loading} error={notes.error} empty={!notes.data?.length}><ul className="mt-3 text-sm divide-y divide-white/10">{notes.data?.slice(0, 5).map(x => (
          <li key={x.id} className={`py-2 ${x.read_at ? "text-paper/60" : ""}`}><Link href={x.report_id ? `/app/reports/${x.report_id}` : "/app/notifications"} className="hover:text-lime">
            <span className="font-semibold">{x.title}</span> · {notifText(t as any, k => ts(k as any), x)}</Link></li>))}</ul></Async></section>
    </div>
  );
}

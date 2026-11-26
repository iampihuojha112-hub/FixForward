"use client";
import { useState } from "react";
import { useTranslations } from "next-intl";
import { Bar, BarChart, CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { useOrg } from "@/lib/session";
import { useApi } from "@/lib/useApi";
import { Async, Stat } from "@/components/State";
import Filters, { EMPTY, FilterState, toQuery } from "@/components/Filters";

const TT = { contentStyle: { background: "#172A36", border: "1px solid #ffffff33" } };
const Chart = ({ title, data, x, y, color, line }: any) => (
  <section><h2 className="text-lg font-semibold mb-3">{title}</h2><div className="h-64" role="img" aria-label={title}><ResponsiveContainer>
    {line ? <LineChart data={data}><CartesianGrid stroke="#ffffff22" /><XAxis dataKey={x} stroke="#F2F5F3" fontSize={11} /><YAxis allowDecimals={false} stroke="#F2F5F3" /><Tooltip {...TT} /><Line dataKey={y} stroke={color} strokeWidth={2} dot /></LineChart>
      : <BarChart data={data}><CartesianGrid stroke="#ffffff22" /><XAxis dataKey={x} stroke="#F2F5F3" fontSize={11} /><YAxis allowDecimals={false} stroke="#F2F5F3" /><Tooltip {...TT} /><Bar dataKey={y} fill={color} /></BarChart>}
  </ResponsiveContainer></div></section>);

export default function AdminHome() {
  const t = useTranslations(); const { orgId } = useOrg(); const [f, setF] = useState<FilterState>(EMPTY);
  const { data: a, loading, error } = useApi<any>(`/api/orgs/${orgId}/analytics?${toQuery(f)}`);
  return (
    <div className="space-y-10">
      <h1 className="text-3xl font-bold">{t("app.dashboard")}</h1>
      <Filters value={f} onChange={setF} />
      <Async loading={loading} error={error}>{a && (<>
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-6"><Stat label={t("common.total")} value={a.total} /><Stat label={t("common.openIssues")} value={a.open} /><Stat label={t("common.highPriority")} value={a.high_priority} />
          <Stat label={t("ui.riskAlerts")} value={a.open_risk_alerts} /><Stat label={t("ui.assigned")} value={a.assigned} /><Stat label={t("ui.inProgress")} value={a.in_progress} /><Stat label={t("ui.resolved")} value={a.resolved} />
          <Stat label={t("common.resolutionHours")} value={a.avg_resolution_hours ?? "–"} /></div>
        <div className="grid grid-cols-2 gap-6 max-w-lg"><Stat label={t("ui.over7")} value={a.backlog.open_over_7_days} /><Stat label={t("ui.over30")} value={a.backlog.open_over_30_days} /></div>
        <div className="grid lg:grid-cols-2 gap-8">
          <Chart title={t("ui.byStatus")} data={Object.entries(a.by_status).map(([k, v]) => ({ name: t(`status.${k}`), v }))} x="name" y="v" color="#D5FF45" />
          <Chart title={t("ui.trend")} data={a.trend.map(([d, n]: [string, number]) => ({ d, n }))} x="d" y="n" color="#38BDF8" line />
          <Chart title={t("ui.byCategory")} data={a.by_category} x="name" y="count" color="#F59E0B" />
          <Chart title={t("ui.byLocation")} data={a.by_location} x="name" y="count" color="#38BDF8" /></div>
        <p className="text-xs text-paper/50">{t("ui.dataNote")}</p></>)}
      </Async>
    </div>
  );
}

"use client";
import Link from "next/link";
import { useState } from "react";
import { useTranslations } from "next-intl";
import { CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { useOrg } from "@/lib/session";
import { useApi } from "@/lib/useApi";
import { api } from "@/lib/api";
import { Async, Stat } from "@/components/State";
import HotspotMap from "@/components/HotspotMap";
import Filters, { EMPTY, FilterState, toQuery } from "@/components/Filters";

const COLORS = ["#D5FF45", "#38BDF8", "#F59E0B", "#F97316", "#A78BFA", "#34D399", "#F472B6"];
export default function Risk() {
  const t = useTranslations(); const { orgId } = useOrg(); const base = `/api/orgs/${orgId}`;
  const [f, setF] = useState<FilterState>(EMPTY); const [filter, setFilter] = useState("");
  const alerts = useApi<any[]>(`${base}/risk${filter ? `?status=${filter}` : ""}`); const dash = useApi<any>(`${base}/risk/dashboard`);
  const mapq = toQuery(f); mapq.set("limit", "100"); const reps = useApi<any[]>(`${base}/reports?${mapq}`);
  const [days, setDays] = useState(60); const [min, setMin] = useState(3); const [msg, setMsg] = useState("");
  const pts = (reps.data ?? []).filter(r => r.latitude != null && r.longitude != null).map(r => ({ lat: r.latitude, lng: r.longitude, title: r.title, priority: r.priority }));
  async function recompute() { setMsg(""); try { const r = await api(`${base}/risk/recompute`, { method: "POST", json: { window_days: days, min_reports: min } }); setMsg(`${r.detected} / +${r.new_alerts}`); alerts.reload(); dash.reload(); } catch (e: any) { setMsg(e.message); } }
  return (
    <div className="space-y-10">
      <h1 className="text-3xl font-bold">{t("app.risk")}</h1>
      <div className="flex flex-wrap items-end gap-4">
        <label className="text-sm">{t("ui.window")}<input type="number" className="input !w-28 block" min={7} max={365} value={days} onChange={e => setDays(+e.target.value)} /></label>
        <label className="text-sm">{t("ui.minReports")}<input type="number" className="input !w-28 block" min={2} max={50} value={min} onChange={e => setMin(+e.target.value)} /></label>
        <button className="btn btn-accent" onClick={recompute}>{t("ui.analyseHistory")}</button><span className="text-sm text-paper/70" role="status">{msg}</span></div>
      <Async loading={dash.loading} error={dash.error}>{dash.data && (<div className="space-y-8">
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-6"><Stat label={t("ui.riskAlerts")} value={(dash.data.alerts_by_status.open ?? 0) + (dash.data.alerts_by_status.acknowledged ?? 0) + (dash.data.alerts_by_status.investigating ?? 0)} />
          <Stat label={t("app.risk")} value={dash.data.recurring_issue_count} />{["open", "investigating", "addressed", "dismissed"].slice(0, 2).map(s => <Stat key={s} label={t(`alert.${s}`)} value={dash.data.alerts_by_status[s] ?? 0} />)}</div>
        <section><h2 className="text-lg font-semibold mb-3">{t("ui.recurringTrend")}</h2>{!dash.data.weekly.length ? <p className="text-paper/60">{t("common.empty")}</p> :
          <div className="h-64" role="img" aria-label={t("ui.recurringTrend")}><ResponsiveContainer><LineChart data={dash.data.weekly}><CartesianGrid stroke="#ffffff22" /><XAxis dataKey="week" stroke="#F2F5F3" fontSize={11} /><YAxis allowDecimals={false} stroke="#F2F5F3" /><Tooltip contentStyle={{ background: "#172A36", border: "1px solid #ffffff33" }} /><Legend />
            {dash.data.categories.map((c: string, i: number) => <Line key={c} dataKey={c} stroke={COLORS[i % COLORS.length]} strokeWidth={2} strokeDasharray={i % 2 ? "5 4" : undefined} />)}</LineChart></ResponsiveContainer></div>}</section>
        {dash.data.hotspots.length > 0 && <section><h2 className="text-lg font-semibold mb-2">{t("ui.hotspots")}</h2><ul className="text-sm">{dash.data.hotspots.map((h: any) => <li key={h.name} className="flex justify-between border-b border-white/10 py-1.5 max-w-md"><span>{h.name}</span><span className="text-lime">{h.alerts}</span></li>)}</ul></section>}</div>)}</Async>
      <section className="space-y-3"><h2 className="text-lg font-semibold">{t("form.location")}</h2><Filters value={f} onChange={setF} /><HotspotMap points={pts} emptyText={t("ui.noCoordsMap")} label={t("ui.mapLabel")} /></section>
      <section className="space-y-4"><div className="flex items-center gap-3"><h2 className="text-lg font-semibold">{t("ui.riskAlerts")}</h2>
        <select className="input !w-auto !min-h-[36px]" aria-label={t("ui.statusLabel")} value={filter} onChange={e => setFilter(e.target.value)}><option value="">{t("ui.all")}</option>{["open", "acknowledged", "investigating", "addressed", "dismissed"].map(s => <option key={s} value={s}>{t(`alert.${s}`)}</option>)}</select></div>
        <Async loading={alerts.loading} error={alerts.error} empty={!alerts.data?.length}><ul className="space-y-4">{alerts.data?.map(a => (
          <li key={a.id} className="panel p-4 space-y-2"><div className="flex flex-wrap justify-between gap-2"><span className="text-lime font-semibold">{a.categories.join(" + ")} · {a.trend}{a.location_name && ` · ${a.location_name}`}</span><span className="text-xs border border-white/30 px-2 py-0.5">{t(`alert.${a.status}`)}</span></div>
            <p className="text-sm">{a.explanation}</p><p className="text-xs text-paper/50">{t("ui.suggestedNote")} · {a.window_days} d · {a.created_at.slice(0, 10)}</p>
            <div className="text-xs"><span className="text-paper/60">{t("ui.supporting")}:</span><ul className="mt-1 space-y-0.5">{a.reports.map((r: any) => <li key={r.id}><span className="text-paper/50">{r.created_at.slice(0, 10)}</span> <Link className="text-signal" href={`/app/reports/${r.id}`}>{r.title}</Link></li>)}</ul></div>
            <div className="flex flex-wrap gap-2">{["acknowledged", "investigating", "addressed", "dismissed"].map(s => <button key={s} className="btn btn-ghost !min-h-[36px] text-xs" onClick={async () => { await api(`${base}/risk/${a.id}`, { method: "PATCH", json: { status: s } }); alerts.reload(); dash.reload(); }}>{t(`alert.${s}`)}</button>)}</div></li>))}</ul></Async></section>
    </div>
  );
}

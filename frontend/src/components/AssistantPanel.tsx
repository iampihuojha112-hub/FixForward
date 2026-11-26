"use client";
import { useState } from "react";
import { useLocale, useTranslations } from "next-intl";
import { useOrg } from "@/lib/session";
import { useApi } from "@/lib/useApi";
import { api } from "@/lib/api";
import Filters, { EMPTY, FilterState } from "./Filters";

export default function AssistantPanel() {
  const t = useTranslations(); const locale = useLocale(); const { orgId, role } = useOrg(); const admin = role === "admin"; const base = `/api/orgs/${orgId}`;
  const [tab, setTab] = useState<"ask" | "summary" | "report">("ask"); const [q, setQ] = useState(""); const [days, setDays] = useState(90); const [f, setF] = useState<FilterState>(EMPTY);
  const [busy, setBusy] = useState(false); const [res, setRes] = useState<any>(null); const [err, setErr] = useState("");
  const hist = useApi<any[]>(`${base}/assistant/history`);
  async function go(fn: () => Promise<any>) { setBusy(true); setErr(""); setRes(null); try { setRes(await fn()); hist.reload(); } catch (e: any) { setErr(e.message); } finally { setBusy(false); } }
  const group = { location_id: f.location_id || null, category_id: f.category_id || null, days, language: locale };
  const text = res?.answer ?? res?.summary ?? res?.draft;
  return (
    <div className="max-w-3xl space-y-6">
      <h1 className="text-3xl font-bold">{t("app.assistant")}</h1>
      {admin && <div role="tablist" className="flex gap-2">{(["ask", "summary", "report"] as const).map(k => <button key={k} role="tab" aria-selected={tab === k} onClick={() => { setTab(k); setRes(null); setErr(""); }} className={`btn ${tab === k ? "btn-accent" : "btn-ghost"}`}>{t(`ui.tab${k === "ask" ? "Ask" : k === "summary" ? "Summary" : "Report"}`)}</button>)}</div>}
      {tab === "ask" ? (
        <form onSubmit={e => { e.preventDefault(); go(() => api(`${base}/assistant/ask`, { method: "POST", json: { question: q, language: locale } })); }} className="flex gap-2">
          <input className="input" required minLength={3} value={q} onChange={e => setQ(e.target.value)} aria-label={t("ui.question")} placeholder={t("ui.question")} /><button className="btn btn-accent" disabled={busy}>{busy ? t("common.loading") : t("ui.ask")}</button></form>
      ) : (
        <div className="space-y-4"><Filters value={f} onChange={setF} /><label className="text-sm block">{t("ui.days")}<input type="number" className="input !w-28 block" min={7} max={730} value={days} onChange={e => setDays(+e.target.value)} /></label>
          <button className="btn btn-accent" disabled={busy} onClick={() => go(() => api(`${base}${tab === "summary" ? "/summaries/group" : "/maintenance-report"}`, { method: "POST", json: group }))}>{busy ? t("common.loading") : t("ui.generate")}</button></div>)}
      {err && <p role="alert" className="text-amber2">{err}</p>}
      {res && <div className="panel p-5 space-y-3">{res.note && <p className="text-xs text-amber2 font-semibold">{t("ui.aiNote")}</p>}<p className="whitespace-pre-wrap">{text}</p>
        {!!res.sources?.length && <ul className="text-sm text-paper/70 border-t border-white/10 pt-2">{res.sources.map((s: any, i: number) => <li key={i}>[{i + 1}] {s.title}{s.page ? `, p. ${s.page}` : ""}{s.section ? ` — ${s.section}` : ""}</li>)}</ul>}</div>}
      {!!hist.data?.length && tab === "ask" && <details className="text-sm"><summary className="cursor-pointer text-paper/70">{t("ui.earlier")}</summary><ul className="mt-2 space-y-3">{hist.data.map(c => <li key={c.id} className="border-b border-white/10 pb-2">{c.messages.map((m: any) => <p key={m.id} className={m.role === "user" ? "font-semibold" : "text-paper/70 whitespace-pre-wrap"}>{m.content}</p>)}</li>)}</ul></details>}
    </div>
  );
}

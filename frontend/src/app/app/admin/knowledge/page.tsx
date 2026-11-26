"use client";
import { useRef, useState } from "react";
import { useTranslations } from "next-intl";
import { useOrg } from "@/lib/session";
import { useApi } from "@/lib/useApi";
import { api } from "@/lib/api";
import { Async } from "@/components/State";

const COLOR: Record<string, string> = { indexed: "border-green-400 text-green-400", failed: "border-red-400 text-red-400", pending: "border-white/30", superseded: "border-white/20 text-paper/40" };
export default function Knowledge() {
  const t = useTranslations(); const { orgId } = useOrg(); const docsPath = `/api/orgs/${orgId}/documents`;
  const { data, loading, error, reload } = useApi<any[]>(docsPath); const ref = useRef<HTMLInputElement>(null); const [msg, setMsg] = useState("");
  const run = async (fn: () => Promise<any>, ok?: string) => { setMsg(""); try { await fn(); if (ok) setMsg(ok); reload(); } catch (e: any) { setMsg(e.message); } };
  return (
    <div className="max-w-3xl space-y-6"><h1 className="text-3xl font-bold">{t("app.knowledge")}</h1>
      <form onSubmit={e => { e.preventDefault(); const f = ref.current?.files?.[0]; if (!f) return; const fd = new FormData(); fd.append("file", f); run(async () => { await api(docsPath, { method: "POST", form: fd }); if (ref.current) ref.current.value = ""; }, t("ui.uploaded")); }} className="flex flex-wrap gap-3">
        <input ref={ref} className="input !w-auto" type="file" accept=".pdf,.docx,.txt" aria-label={t("ui.upload")} /><button className="btn btn-accent">{t("ui.upload")}</button><button type="button" className="btn btn-ghost" onClick={() => reload()}>{t("ui.refresh")}</button></form>
      {msg && <p role="status" className="text-sm text-amber2">{msg}</p>}
      <Async loading={loading} error={error} empty={!data?.length}>
        <ul className="divide-y divide-white/10">{data?.map(d => <li key={d.id} className="py-3 flex flex-wrap justify-between gap-3"><span><span className="font-semibold">{d.title}</span> <span className="text-xs text-paper/50">{t("ui.version")} {d.version}</span>
          {d.error && <span className="block text-sm text-red-400">{d.error}</span>}</span>
          <span className="flex gap-3 items-center"><span className={`text-xs border px-2 py-0.5 ${COLOR[d.status]}`}>{t(`ui.doc${d.status}`)}</span>
            {d.status !== "superseded" && <button className="text-sm text-signal hover:underline" onClick={() => run(() => api(`${docsPath}/${d.id}/reindex`, { method: "POST" }), t("ui.uploaded"))}>{t("ui.reindex")}</button>}
            <button className="text-sm text-red-300 hover:underline" onClick={() => run(() => api(`${docsPath}/${d.id}`, { method: "DELETE" }))}>{t("ui.delete")}</button></span></li>)}</ul></Async></div>
  );
}

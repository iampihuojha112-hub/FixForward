"use client";
import { useState } from "react";
import { useTranslations } from "next-intl";
import { api } from "@/lib/api";
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { useOrg } from "@/lib/session";
import { useApi } from "@/lib/useApi";
import { Async } from "@/components/State";

export default function Models() {
  const t = useTranslations(); const { orgId } = useOrg(); const { data, loading, error, reload } = useApi<any[]>(`/api/orgs/${orgId}/models`);
  const [version, setVersion] = useState("v1"); const [dataset, setDataset] = useState(""); const [msg, setMsg] = useState("");
  async function importExperiment(file: File | undefined) {
    if (!file) return; setMsg("");
    try { const e = JSON.parse(await file.text());
      await api(`/api/orgs/${orgId}/models`, { method: "POST", json: { architecture: e.architecture, version, dataset: dataset || null, state: e.state ?? "trained", train_config: e.config ? { ...e.config, training_seconds: e.training_seconds ?? null } : null, seed: e.seed ?? null, metrics: e.metrics ?? null, artifact_path: e.artifact_path ?? null, code_version: e.code_version ?? null } });
      reload(); } catch (x: any) { setMsg(x.message); }
  }
  const f = (n: any) => (typeof n === "number" ? n.toFixed(3) : "–");
  return (
    <div className="space-y-6">
      <h1 className="text-3xl font-bold">{t("app.models")}</h1>
      <p className="text-sm text-paper/70 max-w-2xl">{t("ui.models")} {t("ui.selectNote")}</p>
      <div className="flex flex-wrap gap-3 items-end"><label className="text-xs">{t("ui.version")}<input className="input !w-28 block" value={version} onChange={e => setVersion(e.target.value)} /></label>
        <label className="text-xs">{t("ui.dataset")}<input className="input !w-56 block" value={dataset} onChange={e => setDataset(e.target.value)} /></label>
        <label className="text-xs">experiments/*.json<input type="file" accept=".json" className="input !w-auto block" onChange={e => importExperiment(e.target.files?.[0])} /></label></div>
      {msg && <p role="alert" className="text-amber2 text-sm">{msg}</p>}
      {(data ?? []).some(m => m.metrics) && <div className="h-64" role="img" aria-label="mAP50 and mAP50-95 by model"><ResponsiveContainer>
        <BarChart data={(data ?? []).filter(m => m.metrics).map(m => ({ name: `${m.architecture} ${m.version}`, mAP50: m.metrics.map50, "mAP50-95": m.metrics.map50_95 }))}>
          <CartesianGrid stroke="#ffffff22" /><XAxis dataKey="name" stroke="#F2F5F3" fontSize={11} /><YAxis domain={[0, 1]} stroke="#F2F5F3" /><Tooltip contentStyle={{ background: "#172A36", border: "1px solid #ffffff33" }} /><Legend />
          <Bar dataKey="mAP50" fill="#D5FF45" /><Bar dataKey="mAP50-95" fill="#38BDF8" /></BarChart></ResponsiveContainer></div>}
      <Async loading={loading} error={error} empty={!data?.length}>
        <div className="overflow-x-auto"><table className="w-full text-left text-sm"><thead className="text-paper/60"><tr><th className="py-2">{t("ui.architecture")}</th><th>{t("ui.version")}</th><th>{t("ui.state")}</th><th>{t("ui.dataset")}</th><th>P</th><th>R</th><th>mAP50</th><th>mAP50-95</th><th>ms</th><th>MB</th><th>s</th><th /></tr></thead>
          <tbody>{data?.map(m => <tr key={m.id} className="border-t border-white/10"><td className="py-3">{m.architecture}</td><td>{m.version}</td><td>{m.state}</td><td>{m.dataset ?? "–"}</td>
            <td>{f(m.metrics?.precision)}</td><td>{f(m.metrics?.recall)}</td><td>{f(m.metrics?.map50)}</td><td>{f(m.metrics?.map50_95)}</td><td>{m.metrics?.speed_ms?.inference?.toFixed?.(1) ?? "–"}</td><td>{m.metrics?.model_size_mb ?? "–"}</td><td>{m.train_config?.training_seconds ?? "–"}</td><td>{m.is_selected ? <span className="text-lime font-semibold">{t("ui.selected")}</span> : <button className="text-signal hover:underline" onClick={async () => { try { await api(`/api/orgs/${orgId}/models/${m.id}/select`, { method: "POST" }); reload(); } catch (x: any) { setMsg(x.message); } }}>{t("ui.useModel")}</button>}</td></tr>)}</tbody></table></div>
      </Async>
    </div>
  );
}

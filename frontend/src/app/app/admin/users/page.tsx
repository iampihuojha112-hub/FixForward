"use client";
import { useState } from "react";
import { useTranslations } from "next-intl";
import { useOrg } from "@/lib/session";
import { useApi } from "@/lib/useApi";
import { api } from "@/lib/api";
import { Async } from "@/components/State";

export default function Users() {
  const t = useTranslations(); const { orgId } = useOrg(); const base = `/api/orgs/${orgId}`; const { data, loading, error, reload } = useApi<any[]>(`${base}/members`); const invite = useApi<any>(`${base}/invite`); const [msg, setMsg] = useState("");
  const run = async (fn: () => Promise<any>) => { setMsg(""); try { await fn(); await reload(); } catch (e: any) { setMsg(e.message); } };
  return (
    <div className="space-y-6"><h1 className="text-3xl font-bold">{t("ui.users")}</h1>
      <p className="text-sm text-paper/70">{t("auth.invite")}: <code className="px-2 py-1 bg-slate2 text-lime">{invite.data?.invite_code ?? "…"}</code></p>
      <Async loading={loading} error={error} empty={!data?.length}>
        <table className="w-full text-left text-sm"><thead className="text-paper/60"><tr><th className="py-2">{t("ui.fullName")}</th><th>{t("ui.email")}</th><th>{t("ui.role")}</th><th>{t("ui.joined")}</th><th /></tr></thead>
          <tbody>{data?.map(m => <tr key={m.user_id} className="border-t border-white/10"><td className="py-3">{m.full_name ?? "–"}</td><td>{m.email}</td>
            <td><select className="input !w-40 !min-h-[36px]" aria-label={t("ui.role")} value={m.role} onChange={e => run(() => api(`${base}/members/${m.user_id}`, { method: "PATCH", json: { role: e.target.value } }))}><option value="admin">{t("ui.roleAdmin")}</option><option value="reporter">{t("ui.roleReporter")}</option></select></td>
            <td className="text-paper/60">{m.joined_at.slice(0, 10)}</td><td><button className="text-red-300 hover:underline" onClick={() => confirm(t("ui.confirmRemove")) && run(() => api(`${base}/members/${m.user_id}`, { method: "DELETE" }))}>{t("ui.remove")}</button></td></tr>)}</tbody></table></Async>
      {msg && <p role="alert" className="text-amber2 text-sm">{msg}</p>}</div>
  );
}

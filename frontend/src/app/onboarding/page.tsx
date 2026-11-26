"use client";
import { useState } from "react";
import { useRouter } from "next/navigation";
import { useTranslations } from "next-intl";
import AuthShell from "@/components/AuthShell";
import Field from "@/components/Field";
import { api } from "@/lib/api";

const TYPES = ["education", "healthcare", "corporate", "residential", "industrial", "public"];
export default function Onboarding() {
  const t = useTranslations(); const router = useRouter();
  const [name, setName] = useState(""); const [type, setType] = useState("corporate"); const [code, setCode] = useState(""); const [err, setErr] = useState("");
  async function go(fn: () => Promise<{ id: string }>) {
    setErr("");
    try { const r = await fn(); localStorage.setItem("ff_org", r.id); router.push("/app"); } catch (e: any) { setErr(e.message); }
  }
  return (
    <AuthShell>
      <h1 className="text-3xl font-bold mb-6">{t("auth.welcome")}</h1>
      <form onSubmit={e => { e.preventDefault(); go(() => api("/api/orgs", { method: "POST", json: { name, org_type: type } })); }} className="space-y-4">
        <Field label={t("auth.orgName")}><input className="input" required minLength={2} value={name} onChange={e => setName(e.target.value)} /></Field>
        <Field label={t("auth.orgType")}><select className="input" value={type} onChange={e => setType(e.target.value)}>{TYPES.map(x => <option key={x}>{x}</option>)}</select></Field>
        <button className="btn btn-accent w-full justify-center">{t("auth.createOrg")}</button>
      </form>
      <p className="my-6 text-center text-sm text-paper/50">{t("auth.or")}</p>
      <form onSubmit={e => { e.preventDefault(); go(() => api("/api/orgs/join", { method: "POST", json: { invite_code: code } })); }} className="space-y-4">
        <Field label={t("auth.invite")}><input className="input" required value={code} onChange={e => setCode(e.target.value)} /></Field>
        <button className="btn btn-ghost w-full justify-center">{t("auth.joinOrg")}</button>
      </form>
      {err && <p role="alert" className="mt-4 text-red-400 text-sm">{err}</p>}
    </AuthShell>
  );
}

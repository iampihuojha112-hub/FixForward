"use client";
import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useTranslations } from "next-intl";
import AuthShell from "@/components/AuthShell";
import Field from "@/components/Field";
import { supabase } from "@/lib/supabase";

export default function Login() {
  const t = useTranslations(); const router = useRouter();
  const [email, setEmail] = useState(""); const [password, setPassword] = useState(""); const [err, setErr] = useState(""); const [busy, setBusy] = useState(false);
  async function submit(e: React.FormEvent) {
    e.preventDefault(); setBusy(true); setErr("");
    const { error } = await supabase.auth.signInWithPassword({ email, password });
    setBusy(false);
    if (error) return setErr(error.message);
    router.push("/app");
  }
  return (
    <AuthShell>
      <h1 className="text-3xl font-bold mb-6">{t("auth.signin")}</h1>
      <form onSubmit={submit} className="space-y-4">
        <Field label={t("auth.email")}><input className="input" type="email" required value={email} onChange={e => setEmail(e.target.value)} autoComplete="email" /></Field>
        <Field label={t("auth.password")}><input className="input" type="password" required value={password} onChange={e => setPassword(e.target.value)} autoComplete="current-password" /></Field>
        {err && <p role="alert" className="text-red-400 text-sm">{err}</p>}
        <button className="btn btn-accent w-full justify-center" disabled={busy}>{busy ? t("common.loading") : t("auth.signin")}</button>
      </form>
      <p className="mt-4 text-sm"><Link href="/forgot" className="text-signal">{t("auth.forgot")}</Link></p>
      <p className="mt-2 text-sm">{t("auth.none")} <Link href="/register" className="text-signal">{t("auth.signup")}</Link></p>
    </AuthShell>
  );
}

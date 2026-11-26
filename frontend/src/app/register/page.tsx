"use client";
import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useLocale, useTranslations } from "next-intl";
import AuthShell from "@/components/AuthShell";
import Field from "@/components/Field";
import { supabase } from "@/lib/supabase";

export default function Register() {
  const t = useTranslations(); const locale = useLocale(); const router = useRouter();
  const [f, setF] = useState({ name: "", email: "", password: "" }); const [err, setErr] = useState(""); const [busy, setBusy] = useState(false);
  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (f.password.length < 8) return setErr(t("auth.passwordShort"));
    setBusy(true); setErr("");
    const { data, error } = await supabase.auth.signUp({ email: f.email, password: f.password, options: { data: { full_name: f.name, preferred_language: locale } } });
    setBusy(false);
    if (error) return setErr(error.message);
    if (data.session) router.push("/onboarding"); else setErr("Check your email to confirm your account, then sign in.");
  }
  return (
    <AuthShell>
      <h1 className="text-3xl font-bold mb-6">{t("auth.signup")}</h1>
      <form onSubmit={submit} className="space-y-4">
        <Field label={t("auth.name")}><input className="input" required value={f.name} onChange={e => setF({ ...f, name: e.target.value })} autoComplete="name" /></Field>
        <Field label={t("auth.email")}><input className="input" type="email" required value={f.email} onChange={e => setF({ ...f, email: e.target.value })} autoComplete="email" /></Field>
        <Field label={t("auth.password")}><input className="input" type="password" required minLength={8} value={f.password} onChange={e => setF({ ...f, password: e.target.value })} autoComplete="new-password" /></Field>
        {err && <p role="alert" className="text-amber2 text-sm">{err}</p>}
        <button className="btn btn-accent w-full justify-center" disabled={busy}>{busy ? t("common.loading") : t("auth.signup")}</button>
      </form>
      <p className="mt-4 text-sm">{t("auth.have")} <Link href="/login" className="text-signal">{t("auth.signin")}</Link></p>
    </AuthShell>
  );
}

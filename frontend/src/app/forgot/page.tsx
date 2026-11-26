"use client";
import { useState } from "react";
import { useTranslations } from "next-intl";
import AuthShell from "@/components/AuthShell";
import Field from "@/components/Field";
import { supabase } from "@/lib/supabase";

export default function Forgot() {
  const t = useTranslations(); const [email, setEmail] = useState(""); const [msg, setMsg] = useState(""); const [err, setErr] = useState("");
  async function submit(e: React.FormEvent) {
    e.preventDefault(); setErr("");
    const { error } = await supabase.auth.resetPasswordForEmail(email, { redirectTo: `${location.origin}/reset-password` });
    if (error) setErr(error.message); else setMsg(t("auth.sent"));
  }
  return (
    <AuthShell>
      <h1 className="text-3xl font-bold mb-6">{t("auth.forgot")}</h1>
      <form onSubmit={submit} className="space-y-4">
        <Field label={t("auth.email")}><input className="input" type="email" required value={email} onChange={e => setEmail(e.target.value)} /></Field>
        {err && <p role="alert" className="text-red-400 text-sm">{err}</p>}{msg && <p role="status" className="text-lime text-sm">{msg}</p>}
        <button className="btn btn-accent w-full justify-center">{t("auth.send")}</button>
      </form>
    </AuthShell>
  );
}

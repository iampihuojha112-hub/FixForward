"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { useTranslations } from "next-intl";
import AuthShell from "@/components/AuthShell";
import Field from "@/components/Field";
import { supabase } from "@/lib/supabase";

/** Landing page of the password-reset email link. Supabase puts a recovery session in the URL; we then set the new password. */
export default function ResetPassword() {
  const t = useTranslations(); const [ready, setReady] = useState(false); const [pw, setPw] = useState(""); const [err, setErr] = useState(""); const [done, setDone] = useState(false);
  useEffect(() => {
    const { data } = supabase.auth.onAuthStateChange((ev) => { if (ev === "PASSWORD_RECOVERY") setReady(true); });
    supabase.auth.getSession().then(r => { if (r.data.session && location.hash.includes("type=recovery")) setReady(true); });
    return () => data.subscription.unsubscribe();
  }, []);
  async function submit(e: React.FormEvent) {
    e.preventDefault(); setErr("");
    if (pw.length < 8) return setErr(t("auth.password") + " ≥ 8");
    const { error } = await supabase.auth.updateUser({ password: pw });
    if (error) setErr(error.message); else { setDone(true); await supabase.auth.signOut(); }
  }
  return (
    <AuthShell>
      <h1 className="text-3xl font-bold mb-6">{t("ui.setPassword")}</h1>
      {done ? <p role="status" className="text-lime">{t("ui.passwordUpdated")} <Link className="text-signal" href="/login">{t("auth.signin")}</Link></p>
        : !ready ? <p className="text-amber2">{t("ui.resetInvalid")}</p>
        : <form onSubmit={submit} className="space-y-4"><Field label={t("ui.newPassword")}><input className="input" type="password" minLength={8} required value={pw} onChange={e => setPw(e.target.value)} autoComplete="new-password" /></Field>
            {err && <p role="alert" className="text-red-400 text-sm">{err}</p>}<button className="btn btn-accent w-full justify-center">{t("ui.setPassword")}</button></form>}
    </AuthShell>
  );
}

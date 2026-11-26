"use client";
import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { useTranslations } from "next-intl";
import Field from "@/components/Field";
import { useApi } from "@/lib/useApi";
import { api } from "@/lib/api";

export default function Profile() {
  const t = useTranslations(); const router = useRouter(); const { data, loading } = useApi<any>("/api/me/profile");
  const [name, setName] = useState(""); const [lang, setLang] = useState("en"); const [msg, setMsg] = useState("");
  useEffect(() => { if (data) { setName(data.full_name ?? ""); setLang(data.preferred_language ?? "en"); } }, [data]);
  async function save(e: React.FormEvent) {
    e.preventDefault(); setMsg("");
    try { await api("/api/me/profile", { method: "PUT", json: { full_name: name || null, preferred_language: lang } });
      document.cookie = `locale=${lang}; path=/; max-age=31536000; samesite=lax`; setMsg(t("ui.saved")); router.refresh(); }
    catch (e: any) { setMsg(e.message); }
  }
  if (loading) return <p>{t("common.loading")}</p>;
  return (
    <form onSubmit={save} className="max-w-md space-y-5"><h1 className="text-3xl font-bold">{t("ui.profile")}</h1>
      <Field label={t("ui.fullName")}><input className="input" value={name} maxLength={120} onChange={e => setName(e.target.value)} /></Field>
      <Field label={t("ui.language")}><select className="input" value={lang} onChange={e => setLang(e.target.value)}><option value="en">English</option><option value="hi">हिन्दी</option><option value="kn">ಕನ್ನಡ</option></select></Field>
      <button className="btn btn-accent">{t("ui.saveProfile")}</button>{msg && <p role="status" className="text-lime text-sm">{msg}</p>}</form>
  );
}

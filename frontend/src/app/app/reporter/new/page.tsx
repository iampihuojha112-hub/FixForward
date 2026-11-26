"use client";
import { useState } from "react";
import { useRouter } from "next/navigation";
import { useLocale, useTranslations } from "next-intl";
import Field from "@/components/Field";
import AnnotatedImage from "@/components/AnnotatedImage";
import { useOrg } from "@/lib/session";
import { useApi } from "@/lib/useApi";
import { api } from "@/lib/api";
import { supabase } from "@/lib/supabase";

export default function NewReport() {
  const t = useTranslations(); const locale = useLocale() as "en" | "hi" | "kn"; const router = useRouter(); const { orgId } = useOrg();
  const cats = useApi<any[]>(`/api/orgs/${orgId}/categories`); const locs = useApi<any[]>(`/api/orgs/${orgId}/locations`);
  const [f, setF] = useState({ title: "", description: "", category_id: "", location_id: "", severity: 3, safety_risk: false, latitude: "", longitude: "" });
  const [files, setFiles] = useState<File[]>([]); const [errors, setErrors] = useState<Record<string, string>>({}); const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState(""); const [cv, setCv] = useState<any>(null); const [sugg, setSugg] = useState<any>(null);
  const preview = files[0] ? URL.createObjectURL(files[0]) : "";

  function validate() {
    const e: Record<string, string> = {};
    if (f.title.trim().length < 3) e.title = t("form.required");
    if (f.description.trim().length < 5) e.description = t("form.min");
    const la = f.latitude.trim(), lo = f.longitude.trim();
    if ((la === "") !== (lo === "") || (la && (isNaN(+la) || +la < -90 || +la > 90)) || (lo && (isNaN(+lo) || +lo < -180 || +lo > 180))) e.latitude = t("ui.coordsHint");
    setErrors(e); return !Object.keys(e).length;
  }
  function locate() { navigator.geolocation?.getCurrentPosition(p => setF(s => ({ ...s, latitude: p.coords.latitude.toFixed(6), longitude: p.coords.longitude.toFixed(6) })), () => setMsg("Location permission was denied")); }
  async function analyzePreview() {
    if (!files[0]) return; setCv(null); setMsg("");
    const fd = new FormData(); fd.append("file", files[0]);
    try { setCv(await api(`/api/orgs/${orgId}/cv/predict`, { method: "POST", form: fd })); }
    catch (e: any) { setMsg(e.message); }     // e.g. "Computer Vision model is not configured or loaded."
  }
  async function improve() {
    setSugg(null); setMsg("");
    try { setSugg(await api(`/api/orgs/${orgId}/assistant/improve-description`, { method: "POST", json: { title: f.title || "-", description: f.description, language: locale } })); }
    catch (e: any) { setMsg(e.message); }
  }
  async function submit(e: React.FormEvent) {
    e.preventDefault(); if (!validate()) return; setBusy(true); setMsg("");
    try {
      const body: any = { title: f.title, description: f.description, severity: f.severity, safety_risk: f.safety_risk, category_id: f.category_id || null, location_id: f.location_id || null,
        latitude: f.latitude.trim() ? +f.latitude : null, longitude: f.longitude.trim() ? +f.longitude : null };
      const rep = await api(`/api/orgs/${orgId}/reports`, { method: "POST", json: body });
      for (const file of files) {
        const path = `${orgId}/${rep.id}/${crypto.randomUUID()}-${file.name.replace(/[^\w.-]/g, "_")}`;
        const up = await supabase.storage.from("evidence").upload(path, file, { contentType: file.type });
        if (up.error) throw new Error(up.error.message);
        await api(`/api/orgs/${orgId}/reports/${rep.id}/evidence`, { method: "POST", json: { storage_path: path } });
      }
      if (files.length) await api(`/api/orgs/${orgId}/reports/${rep.id}/analyze`, { method: "POST" }).catch(() => {});   // results (or "not configured") are shown on the report page
      router.push(`/app/reports/${rep.id}`);
    } catch (e: any) { setMsg(e.message); } finally { setBusy(false); }
  }
  return (
    <form onSubmit={submit} className="max-w-2xl space-y-5" noValidate>
      <h1 className="text-3xl font-bold">{t("app.newReport")}</h1>
      <Field label={t("form.title")} error={errors.title}><input className="input" value={f.title} maxLength={200} onChange={e => setF({ ...f, title: e.target.value })} /></Field>
      <Field label={t("form.description")} error={errors.description}><textarea className="input min-h-[120px]" value={f.description} maxLength={5000} onChange={e => setF({ ...f, description: e.target.value })} /></Field>
      {f.description.trim().length >= 5 && <div><button type="button" className="btn btn-ghost text-sm" onClick={improve}>{t("ui.improve")}</button>
        {sugg && <div className="panel p-3 mt-2 text-sm space-y-2"><p className="text-xs text-amber2 font-semibold">{t("ui.aiNote")}</p><p className="whitespace-pre-wrap">{sugg.suggestion}</p></div>}</div>}
      <div className="grid sm:grid-cols-2 gap-4">
        <Field label={t("form.category")}><select className="input" value={f.category_id} onChange={e => setF({ ...f, category_id: e.target.value })}><option value="" />
          {cats.data?.map(c => <option key={c.id} value={c.id}>{c.labels?.[locale] ?? c.labels?.en ?? c.key}</option>)}</select></Field>
        <Field label={t("form.location")}><select className="input" value={f.location_id} onChange={e => setF({ ...f, location_id: e.target.value })}><option value="" />
          {locs.data?.map(l => <option key={l.id} value={l.id}>{l.name}</option>)}</select></Field>
      </div>
      <fieldset className="grid sm:grid-cols-3 gap-3 items-end"><legend className="text-sm mb-1">{t("ui.coordsHint")}</legend>
        <Field label={t("ui.latitude")} error={errors.latitude}><input className="input" inputMode="decimal" value={f.latitude} onChange={e => setF({ ...f, latitude: e.target.value })} /></Field>
        <Field label={t("ui.longitude")}><input className="input" inputMode="decimal" value={f.longitude} onChange={e => setF({ ...f, longitude: e.target.value })} /></Field>
        <button type="button" className="btn btn-ghost" onClick={locate}>{t("ui.useLocation")}</button></fieldset>
      <Field label={`${t("form.severity")}: ${f.severity}`}><input type="range" min={1} max={5} value={f.severity} onChange={e => setF({ ...f, severity: +e.target.value })} className="w-full accent-lime" /></Field>
      <label className="flex items-center gap-3 min-h-[44px]"><input type="checkbox" className="w-5 h-5 accent-lime" checked={f.safety_risk} onChange={e => setF({ ...f, safety_risk: e.target.checked })} />{t("form.safety")}</label>
      <Field label={t("form.photos")}><input className="input" type="file" accept="image/jpeg,image/png,image/webp" multiple onChange={e => { setFiles(Array.from(e.target.files ?? [])); setCv(null); }} /></Field>
      {files[0] && <button type="button" className="btn btn-ghost" onClick={analyzePreview}>{t("form.analyze")}</button>}
      {cv && <div className="panel p-3 space-y-2"><AnnotatedImage src={preview} detections={cv.detections} alt={t("ui.thumbnailAlt")} />
        <p className="text-sm text-paper/70">{t("ui.detectionsCount", { n: cv.detections.length, version: cv.model_version })}</p></div>}
      {msg && <p role="alert" className="text-amber2 text-sm">{msg}</p>}
      <button className="btn btn-accent" disabled={busy}>{busy ? t("common.loading") : t("form.submit")}</button>
    </form>
  );
}

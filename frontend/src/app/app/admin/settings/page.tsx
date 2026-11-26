"use client";
import { useEffect, useMemo, useState } from "react";
import { useTranslations } from "next-intl";
import { useOrg } from "@/lib/session";
import { useApi } from "@/lib/useApi";
import { api } from "@/lib/api";
import Field from "@/components/Field";

const TYPES = ["education", "healthcare", "corporate", "residential", "industrial", "public"];
const KINDS = ["site", "building", "floor", "room", "area", "asset"]; const LANGS: [string, string][] = [["en", "English"], ["hi", "हिन्दी"], ["kn", "ಕನ್ನಡ"]];

export default function Settings() {
  const t = useTranslations(); const { orgId, name } = useOrg(); const base = `/api/orgs/${orgId}`;
  const invite = useApi<any>(`${base}/invite`); const locs = useApi<any[]>(`${base}/locations`); const people = useApi<any[]>(`${base}/assignees`); const cats = useApi<any[]>(`${base}/categories`);
  const [msg, setMsg] = useState(""); const [org, setOrg] = useState({ name, org_type: "corporate" });
  const [loc, setLoc] = useState({ name: "", kind: "building", parent_id: "", latitude: "", longitude: "" }); const [who, setWho] = useState("");
  const [cat, setCat] = useState({ key: "", en: "", hi: "", kn: "", weight: 5, risk_group: "" });
  const [editLoc, setEditLoc] = useState<{ id: string; name: string; latitude: string; longitude: string } | null>(null);
  const [edits, setEdits] = useState<Record<string, { weight: number; risk_group: string }>>({});
  useEffect(() => { setOrg(o => ({ ...o, name })); }, [name]);
  const go = async (fn: () => Promise<any>, after?: () => void) => { setMsg(""); try { await fn(); after?.(); setMsg(t("ui.saved")); } catch (e: any) { setMsg(e.message); } };

  const tree = useMemo(() => {
    const all = locs.data ?? []; const byParent = new Map<string, any[]>();
    all.forEach(l => { const k = l.parent_id ?? ""; byParent.set(k, [...(byParent.get(k) ?? []), l]); });
    const out: { l: any; depth: number }[] = []; const walk = (pid: string, d: number, seen: Set<string>) => (byParent.get(pid) ?? []).forEach(l => { if (seen.has(l.id)) return; seen.add(l.id); out.push({ l, depth: d }); walk(l.id, d + 1, seen); });
    walk("", 0, new Set()); return out;
  }, [locs.data]);

  return (
    <div className="max-w-3xl space-y-12">
      <h1 className="text-3xl font-bold">{t("app.settings")}: {name}</h1>

      <section className="space-y-3"><h2 className="text-lg font-semibold">{t("ui.orgProfile")}</h2>
        <form className="grid sm:grid-cols-3 gap-3 items-end" onSubmit={e => { e.preventDefault(); go(() => api(base, { method: "PATCH", json: org })); }}>
          <Field label={t("ui.orgName")}><input className="input" required minLength={2} value={org.name} onChange={e => setOrg({ ...org, name: e.target.value })} /></Field>
          <Field label={t("auth.orgType")}><select className="input" value={org.org_type} onChange={e => setOrg({ ...org, org_type: e.target.value })}>{TYPES.map(x => <option key={x}>{x}</option>)}</select></Field>
          <button className="btn btn-accent justify-center">{t("common.save")}</button></form>
        <p className="text-sm">{t("auth.invite")}: <code className="px-2 py-1 bg-slate2 text-lime">{invite.data?.invite_code ?? "…"}</code>
          <button className="ml-3 text-signal hover:underline" onClick={() => go(() => api(`${base}/invite/rotate`, { method: "POST" }), invite.reload)}>{t("ui.rotate")}</button></p></section>

      <section className="space-y-3"><h2 className="text-lg font-semibold">{t("ui.locations")}</h2>
        <form className="grid sm:grid-cols-6 gap-2" onSubmit={e => { e.preventDefault(); const la = loc.latitude.trim(), lo = loc.longitude.trim();
          go(() => api(`${base}/locations`, { method: "POST", json: { name: loc.name, kind: loc.kind, parent_id: loc.parent_id || null, latitude: la ? +la : null, longitude: lo ? +lo : null } }), () => { setLoc({ ...loc, name: "", latitude: "", longitude: "" }); locs.reload(); }); }}>
          <input className="input sm:col-span-2" required placeholder={t("ui.name")} aria-label={t("ui.name")} value={loc.name} onChange={e => setLoc({ ...loc, name: e.target.value })} />
          <select className="input" aria-label={t("ui.kind")} value={loc.kind} onChange={e => setLoc({ ...loc, kind: e.target.value })}>{KINDS.map(k => <option key={k}>{k}</option>)}</select>
          <select className="input" aria-label={t("ui.parent")} value={loc.parent_id} onChange={e => setLoc({ ...loc, parent_id: e.target.value })}><option value="">{t("ui.noParent")}</option>{locs.data?.map(l => <option key={l.id} value={l.id}>{l.name}</option>)}</select>
          <input className="input" placeholder={t("ui.latitude")} aria-label={t("ui.latitude")} inputMode="decimal" value={loc.latitude} onChange={e => setLoc({ ...loc, latitude: e.target.value })} />
          <input className="input" placeholder={t("ui.longitude")} aria-label={t("ui.longitude")} inputMode="decimal" value={loc.longitude} onChange={e => setLoc({ ...loc, longitude: e.target.value })} />
          <button className="btn btn-accent sm:col-span-6 justify-center">{t("common.save")}</button></form>
        <ul className="text-sm divide-y divide-white/10">{tree.map(({ l, depth }) => <li key={l.id} className="py-2 flex justify-between gap-3" style={{ paddingLeft: depth * 20 }}>
          {editLoc && editLoc.id === l.id ? (
            <form className="flex flex-wrap gap-2 items-center w-full" onSubmit={e => { e.preventDefault(); const la = editLoc.latitude.trim(), lo = editLoc.longitude.trim();
              go(() => api(`${base}/locations/${l.id}`, { method: "PATCH", json: { name: editLoc.name, latitude: la ? +la : null, longitude: lo ? +lo : null } }), () => { setEditLoc(null); locs.reload(); }); }}>
              <input className="input !w-48 !min-h-[36px]" required aria-label={t("ui.name")} value={editLoc.name} onChange={e => setEditLoc({ ...editLoc, name: e.target.value })} />
              <input className="input !w-28 !min-h-[36px]" aria-label={t("ui.latitude")} placeholder={t("ui.latitude")} inputMode="decimal" value={editLoc.latitude} onChange={e => setEditLoc({ ...editLoc, latitude: e.target.value })} />
              <input className="input !w-28 !min-h-[36px]" aria-label={t("ui.longitude")} placeholder={t("ui.longitude")} inputMode="decimal" value={editLoc.longitude} onChange={e => setEditLoc({ ...editLoc, longitude: e.target.value })} />
              <button className="text-signal hover:underline">{t("common.save")}</button><button type="button" className="text-paper/60 hover:underline" onClick={() => setEditLoc(null)}>{t("ui.cancel")}</button></form>
          ) : (<>
            <span>{depth > 0 && "└ "}{l.name} <span className="text-paper/50">· {l.kind}{l.latitude != null && ` · ${l.latitude}, ${l.longitude}`}</span></span>
            <span className="flex gap-3"><button className="text-signal hover:underline" onClick={() => setEditLoc({ id: l.id, name: l.name, latitude: l.latitude != null ? String(l.latitude) : "", longitude: l.longitude != null ? String(l.longitude) : "" })}>{t("ui.edit")}</button>
              <button className="text-red-300 hover:underline" onClick={() => go(() => api(`${base}/locations/${l.id}`, { method: "DELETE" }), locs.reload)}>{t("ui.delete")}</button></span></>)}</li>)}</ul></section>

      <section className="space-y-3"><h2 className="text-lg font-semibold">{t("ui.categories")}</h2>
        <form className="grid sm:grid-cols-6 gap-2 items-end" onSubmit={e => { e.preventDefault(); const labels: Record<string, string> = {}; LANGS.forEach(([k]) => { const v = (cat as any)[k].trim(); if (v) labels[k] = v; });
          go(() => api(`${base}/categories`, { method: "POST", json: { key: cat.key, labels, weight: cat.weight, risk_group: cat.risk_group || null } }), () => { setCat({ key: "", en: "", hi: "", kn: "", weight: 5, risk_group: "" }); cats.reload(); }); }}>
          <Field label={t("ui.key")}><input className="input" required pattern="[a-z0-9_]+" value={cat.key} onChange={e => setCat({ ...cat, key: e.target.value })} /></Field>
          {LANGS.map(([k, n]) => <Field key={k} label={t("ui.labelIn", { lang: n })}><input className="input" required={k === "en"} value={(cat as any)[k]} onChange={e => setCat({ ...cat, [k]: e.target.value })} /></Field>)}
          <Field label={t("ui.weight")}><input className="input" type="number" min={0} max={10} value={cat.weight} onChange={e => setCat({ ...cat, weight: +e.target.value })} /></Field>
          <Field label={t("ui.riskGroup")}><input className="input" value={cat.risk_group} onChange={e => setCat({ ...cat, risk_group: e.target.value })} /></Field>
          <button className="btn btn-accent sm:col-span-6 justify-center">{t("ui.addCategory")}</button></form>
        <ul className="text-sm divide-y divide-white/10">{cats.data?.map(c => { const e = edits[c.id] ?? { weight: c.weight, risk_group: c.risk_group ?? "" }; return (
          <li key={c.id} className="py-2 flex flex-wrap items-center justify-between gap-3"><span><b>{c.labels?.en ?? c.key}</b> <span className="text-paper/50">· {c.key}{c.labels?.hi && ` · ${c.labels.hi}`}{c.labels?.kn && ` · ${c.labels.kn}`}</span></span>
            <span className="flex items-center gap-2"><input className="input !w-20 !min-h-[36px]" type="number" min={0} max={10} aria-label={t("ui.weight")} value={e.weight} onChange={x => setEdits({ ...edits, [c.id]: { ...e, weight: +x.target.value } })} />
              <input className="input !w-32 !min-h-[36px]" aria-label={t("ui.riskGroup")} placeholder={t("ui.riskGroup")} value={e.risk_group} onChange={x => setEdits({ ...edits, [c.id]: { ...e, risk_group: x.target.value } })} />
              <button className="text-signal hover:underline" onClick={() => go(() => api(`${base}/categories/${c.id}`, { method: "PATCH", json: { weight: e.weight, risk_group: e.risk_group || null } }), cats.reload)}>{t("common.save")}</button>
              <button className="text-red-300 hover:underline" onClick={() => go(() => api(`${base}/categories/${c.id}`, { method: "DELETE" }), cats.reload)}>{t("ui.delete")}</button></span></li>); })}</ul></section>

      <section className="space-y-3"><h2 className="text-lg font-semibold">{t("ui.people")}</h2>
        <form className="flex gap-2" onSubmit={e => { e.preventDefault(); go(() => api(`${base}/assignees`, { method: "POST", json: { name: who } }), () => { setWho(""); people.reload(); }); }}>
          <input className="input" required placeholder={t("ui.name")} aria-label={t("ui.name")} value={who} onChange={e => setWho(e.target.value)} /><button className="btn btn-accent">{t("common.save")}</button></form>
        <ul className="text-sm divide-y divide-white/10">{people.data?.map(p => <li key={p.id} className="py-2 flex justify-between"><span>{p.name} <span className="text-paper/50">· {p.kind}</span></span>
          <button className="text-red-300 hover:underline" onClick={() => go(() => api(`${base}/assignees/${p.id}`, { method: "DELETE" }), people.reload)}>{t("ui.delete")}</button></li>)}</ul></section>
      {msg && <p role="status" className="text-amber2 text-sm">{msg}</p>}
    </div>
  );
}

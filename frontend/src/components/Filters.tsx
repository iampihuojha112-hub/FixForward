"use client";
import { useTranslations } from "next-intl";
import { useOrg } from "@/lib/session";
import { useApi } from "@/lib/useApi";

export type FilterState = { date_from: string; date_to: string; category_id: string; location_id: string; priority: string; status: string };
export const EMPTY: FilterState = { date_from: "", date_to: "", category_id: "", location_id: "", priority: "", status: "" };
export const toQuery = (f: Partial<FilterState>) => { const p = new URLSearchParams(); Object.entries(f).forEach(([k, v]) => v && p.set(k, v as string)); return p; };

export default function Filters({ value, onChange }: { value: FilterState; onChange: (f: FilterState) => void }) {
  const t = useTranslations(); const { orgId } = useOrg();
  const cats = useApi<any[]>(`/api/orgs/${orgId}/categories`); const locs = useApi<any[]>(`/api/orgs/${orgId}/locations`);
  const set = (k: keyof FilterState) => (e: React.ChangeEvent<HTMLSelectElement | HTMLInputElement>) => onChange({ ...value, [k]: e.target.value });
  return (
    <div className="flex flex-wrap gap-3 items-end" role="search" aria-label={t("ui.filters")}>
      <label className="text-xs">{t("ui.dateFrom")}<input type="date" className="input !w-40 block" value={value.date_from} onChange={set("date_from")} /></label>
      <label className="text-xs">{t("ui.dateTo")}<input type="date" className="input !w-40 block" value={value.date_to} onChange={set("date_to")} /></label>
      <label className="text-xs">{t("form.category")}<select className="input !w-44 block" value={value.category_id} onChange={set("category_id")}><option value="">{t("ui.all")}</option>{cats.data?.map(c => <option key={c.id} value={c.id}>{c.labels?.en ?? c.key}</option>)}</select></label>
      <label className="text-xs">{t("form.location")}<select className="input !w-44 block" value={value.location_id} onChange={set("location_id")}><option value="">{t("ui.all")}</option>{locs.data?.map(l => <option key={l.id} value={l.id}>{l.name}</option>)}</select></label>
      <label className="text-xs">{t("ui.priorityLabel")}<select className="input !w-36 block" value={value.priority} onChange={set("priority")}><option value="">{t("ui.all")}</option>{["low", "medium", "high", "critical"].map(p => <option key={p} value={p}>{t(`priority.${p}`)}</option>)}</select></label>
      <label className="text-xs">{t("ui.statusLabel")}<select className="input !w-40 block" value={value.status} onChange={set("status")}><option value="">{t("ui.all")}</option>{["submitted", "under_review", "info_requested", "assigned", "in_progress", "resolved", "verified", "reopened"].map(s => <option key={s} value={s}>{t(`status.${s}`)}</option>)}</select></label>
      <button className="btn btn-ghost !min-h-[40px]" onClick={() => onChange(EMPTY)}>{t("ui.clear")}</button>
    </div>
  );
}

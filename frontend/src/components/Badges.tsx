import { useTranslations } from "next-intl";
const PRIORITY: Record<string, string> = { low: "text-signal", medium: "text-amber2", high: "text-orange-400", critical: "text-red-400" };
export function PriorityBadge({ value }: { value: string }) {
  const t = useTranslations("priority");
  return <span className={`inline-flex items-center gap-1 text-sm font-semibold ${PRIORITY[value] ?? ""}`}><span aria-hidden>●</span>{t(value)}</span>;
}
export function StatusBadge({ value }: { value: string }) {
  const t = useTranslations("status");
  const done = value === "resolved" || value === "verified";
  return <span className={`inline-block border px-2 py-0.5 text-xs font-semibold ${done ? "border-green-400 text-green-400" : "border-white/30"}`}>{t(value)}</span>;
}

/** Localised notification text built from the notification kind (the database stores English as a fallback only). */
export function notifText(t: (k: string, v?: any) => string, ts: (k: string) => string, n: { kind: string; body?: string }) {
  if (n.kind.startsWith("status_")) return t("notif.status", { status: ts(n.kind.slice(7)) });
  if (n.kind.startsWith("reporter_")) return t("notif.reporter_update", { status: ts(n.kind.slice(9)) });
  if (["report_received", "new_report", "high_attention", "risk_alert"].includes(n.kind)) return t(`notif.${n.kind}`);
  return n.body ?? "";
}

import { useTranslations } from "next-intl";
export function Async({ loading, error, empty, children }: { loading?: boolean; error?: string; empty?: boolean; children: React.ReactNode }) {
  const t = useTranslations("common");
  if (loading) return <p className="text-paper/60" role="status">{t("loading")}</p>;
  if (error) return <p role="alert" className="text-red-400">{t("error")}: {error}</p>;
  if (empty) return <p className="text-paper/60">{t("empty")}</p>;
  return <>{children}</>;
}
export const Stat = ({ label, value }: { label: string; value: React.ReactNode }) => (
  <div className="border-t border-white/20 pt-3"><div className="font-heading text-4xl text-lime">{value}</div><div className="text-sm text-paper/70">{label}</div></div>
);

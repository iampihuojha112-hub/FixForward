"use client";
import { useLocale, useTranslations } from "next-intl";
import { useRouter } from "next/navigation";
import { api } from "@/lib/api";
import { supabase } from "@/lib/supabase";

const NAMES = { en: "English", hi: "हिन्दी", kn: "ಕನ್ನಡ" } as const;
export default function LangSwitch() {
  const locale = useLocale(); const t = useTranslations("ui"); const router = useRouter();
  async function change(l: string) {
    document.cookie = `locale=${l}; path=/; max-age=31536000; samesite=lax`;
    const { data } = await supabase.auth.getSession();
    if (data.session) api("/api/me/language", { method: "PUT", json: { preferred_language: l } }).catch(() => {});
    router.refresh();
  }
  return (
    <select aria-label={t("language")} value={locale} onChange={e => change(e.target.value)} className="input !w-auto !min-h-[36px] text-sm">
      {Object.entries(NAMES).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
    </select>
  );
}

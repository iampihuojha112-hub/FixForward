import { getRequestConfig } from "next-intl/server";
import { cookies } from "next/headers";

export const LOCALES = ["en", "hi", "kn"] as const;
export default getRequestConfig(async () => {
  const c = cookies().get("locale")?.value;
  const locale = (LOCALES as readonly string[]).includes(c ?? "") ? (c as string) : "en";
  const messages = (await import(`../messages/${locale}.json`)).default;
  const fallback = locale === "en" ? messages : (await import("../messages/en.json")).default;   // missing keys fall back to English
  const merge = (a: any, b: any): any => Object.fromEntries(Object.keys({ ...a, ...b }).map(k =>
    [k, typeof a[k] === "object" && typeof b?.[k] === "object" ? merge(a[k], b[k]) : (b?.[k] ?? a[k])]));
  return { locale, messages: merge(fallback, messages) };
});

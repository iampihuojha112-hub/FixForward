import Link from "next/link";
import { useTranslations } from "next-intl";
import Logo from "./Logo";
import LangSwitch from "./LangSwitch";
export default function AuthShell({ children }: { children: React.ReactNode }) {
  const t = useTranslations();
  return (
    <main className="min-h-screen grid lg:grid-cols-2">
      <div className="hidden lg:flex flex-col justify-between bg-slate2 p-10 border-r border-white/10">
        <Link href="/"><Logo /></Link>
        <p className="font-heading text-3xl leading-snug max-w-md">{t("tagline")}</p>
        <span className="text-sm text-paper/50">English · हिन्दी · ಕನ್ನಡ</span>
      </div>
      <div className="p-6 sm:p-12 flex flex-col"><div className="self-end"><LangSwitch /></div>
        <div className="m-auto w-full max-w-sm">{children}</div></div>
    </main>
  );
}

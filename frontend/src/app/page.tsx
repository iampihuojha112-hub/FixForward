import Link from "next/link";
import { useTranslations } from "next-intl";
import { ShieldCheck, Lock, KeyRound, Database } from "lucide-react";
import Logo from "@/components/Logo";
import SitePlan from "@/components/SitePlan";
import PhotoBoxes from "@/components/PhotoBoxes";
import RiskTimeline from "@/components/RiskTimeline";
import LangSwitch from "@/components/LangSwitch";

export default function Landing() {
  const t = useTranslations();
  const steps = [1, 2, 3, 4, 5];
  const orgs = ["edu", "health", "corp", "res", "ind", "pub"];
  const sec = [[Database, "p1"], [Lock, "p2"], [ShieldCheck, "p3"], [KeyRound, "p4"]] as const;
  return (
    <main>
      <header className="sticky top-0 z-20 bg-midnight/95 backdrop-blur border-b border-white/10">
        <nav className="mx-auto max-w-6xl px-5 h-16 flex items-center justify-between gap-4" aria-label="Main">
          <Link href="/" aria-label="FixForward"><Logo /></Link>
          <div className="hidden md:flex gap-7 text-sm">
            <a href="#how" className="hover:text-lime">{t("nav.how")}</a><a href="#intelligence" className="hover:text-lime">{t("nav.features")}</a>
            <a href="#orgs" className="hover:text-lime">{t("nav.orgs")}</a><a href="#security" className="hover:text-lime">{t("nav.security")}</a>
          </div>
          <div className="flex items-center gap-3"><LangSwitch /><Link href="/login" className="hidden sm:inline text-sm">{t("nav.signin")}</Link>
            <Link href="/register" className="btn btn-accent text-sm">{t("nav.start")}</Link></div>
        </nav>
      </header>

      <section className="mx-auto max-w-6xl px-5 pt-16 pb-20 grid lg:grid-cols-12 gap-10 items-center">
        <div className="lg:col-span-7">
          <p className="text-lime text-sm font-semibold tracking-wide mb-5">{t("hero.eyebrow")}</p>
          <h1 className="text-4xl sm:text-5xl lg:text-6xl font-bold">{t("hero.title")}</h1>
          <p className="mt-6 text-lg max-w-xl text-paper/80">{t("hero.sub")}</p>
          <div className="mt-8 flex flex-wrap gap-3">
            <Link href="/register" className="btn btn-accent">{t("hero.cta1")}</Link>
            <a href="#how" className="btn btn-ghost">{t("hero.cta2")}</a>
          </div>
          <p className="mt-6 text-sm text-paper/60">{t("hero.note")}</p>
        </div>
        <div className="lg:col-span-5 panel p-3"><SitePlan /></div>
      </section>

      <section id="how" className="mx-auto max-w-6xl px-5 py-20 rule">
        <h2 className="text-3xl sm:text-4xl font-bold max-w-2xl">{t("how.title")}</h2>
        <ol className="mt-12 grid md:grid-cols-5 gap-x-6 gap-y-10">
          {steps.map(n => (
            <li key={n} className="rule pt-4"><span className="font-heading text-lime text-3xl">0{n}</span>
              <h3 className="mt-2 text-xl font-semibold">{t(`how.s${n}t`)}</h3><p className="mt-2 text-sm text-paper/75">{t(`how.s${n}d`)}</p></li>))}
        </ol>
      </section>

      <section id="intelligence" className="mx-auto max-w-6xl px-5 py-20 rule space-y-24">
        <div className="grid lg:grid-cols-2 gap-10 items-center">
          <div><span className="text-lime text-sm font-semibold">01 · Computer vision</span>
            <h2 className="mt-3 text-3xl font-bold">{t("cv.title")}</h2><p className="mt-4 text-paper/80">{t("cv.text")}</p>
            <p className="mt-3 text-sm text-amber2">{t("cv.note")}</p></div>
          <div className="panel p-3"><PhotoBoxes label={t("cv.badge")} /><p className="mt-2 text-xs text-paper/60">{t("cv.badge")}</p></div>
        </div>
        <div className="grid lg:grid-cols-2 gap-10 items-center">
          <div className="lg:order-2"><span className="text-lime text-sm font-semibold">02 · Machine learning</span>
            <h2 className="mt-3 text-3xl font-bold">{t("dup.title")}</h2><p className="mt-4 text-paper/80">{t("dup.text")}</p></div>
          <div className="lg:order-1 space-y-2 text-sm">
            {[["Water leaking from ceiling in corridor", "0.82"], ["Ceiling leak near the lab corridor", "0.77"], ["Broken street light at gate", "0.08"]].map(([a, s]) => (
              <div key={a} className="flex justify-between gap-4 border-b border-white/15 py-2"><span>{a}</span><span className={Number(s) > 0.5 ? "text-lime font-semibold" : "text-paper/50"}>{s}</span></div>))}
            <p className="text-xs text-paper/60">{t("cv.badge")}</p></div>
        </div>
        <div className="grid lg:grid-cols-2 gap-10 items-center">
          <div><span className="text-lime text-sm font-semibold">03 · Recurring risk</span>
            <h2 className="mt-3 text-3xl font-bold">{t("risk.title")}</h2><p className="mt-4 text-paper/80">{t("risk.text")}</p></div>
          <div className="panel p-5"><RiskTimeline /><p className="mt-3 text-xs text-lime font-semibold">{t("risk.example")}</p><p className="text-sm">{t("risk.exampleText")}</p></div>
        </div>
        <div className="grid lg:grid-cols-2 gap-10 items-center">
          <div className="lg:order-2"><span className="text-lime text-sm font-semibold">04 · Generative AI + RAG</span>
            <h2 className="mt-3 text-3xl font-bold">{t("rag.title")}</h2><p className="mt-4 text-paper/80">{t("rag.text")}</p></div>
          <figure className="lg:order-1 border-l-2 border-lime pl-5"><p className="text-paper/70 text-sm">“{t("rag.q")}”</p>
            <p className="mt-3 text-xs text-amber2 font-semibold">{t("rag.a")}</p><p className="mt-1 text-sm text-paper/60">{t("rag.src")}</p>
            <figcaption className="mt-3 text-xs text-paper/50">{t("cv.badge")}</figcaption></figure>
        </div>
      </section>

      <section id="orgs" className="mx-auto max-w-6xl px-5 py-20 rule">
        <h2 className="text-3xl font-bold max-w-xl">{t("orgs.title")}</h2>
        <ul className="mt-10 grid sm:grid-cols-2 lg:grid-cols-3">{orgs.map(o => <li key={o} className="rule py-5 pr-6 text-lg">{t(`orgs.${o}`)}</li>)}</ul>
      </section>

      <section id="security" className="mx-auto max-w-6xl px-5 py-20 rule grid lg:grid-cols-12 gap-10">
        <div className="lg:col-span-5"><h2 className="text-3xl font-bold">{t("sec.title")}</h2><p className="mt-4 text-paper/80">{t("sec.text")}</p></div>
        <ul className="lg:col-span-7 grid sm:grid-cols-2 gap-6">{sec.map(([Icon, k]) => <li key={k} className="flex gap-3"><Icon className="text-lime shrink-0" size={22} aria-hidden /><span>{t(`sec.${k}`)}</span></li>)}</ul>
      </section>

      <section className="bg-lime text-midnight"><div className="mx-auto max-w-6xl px-5 py-20 flex flex-wrap items-center justify-between gap-6">
        <h2 className="text-4xl sm:text-5xl font-bold">{t("cta.title")}</h2>
        <Link href="/register" className="btn bg-midnight text-paper hover:bg-slate2">{t("cta.button")}</Link></div></section>

      <footer className="mx-auto max-w-6xl px-5 py-10 flex flex-wrap justify-between gap-4 text-sm text-paper/60">
        <Logo /><span>{t("footer.tag")}</span><span>© {new Date().getFullYear()} {t("footer.rights")}</span>
      </footer>
    </main>
  );
}

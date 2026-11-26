"use client";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useTranslations } from "next-intl";
import { Bell, LayoutDashboard, FilePlus2, List, Radar, Bot, BookOpen, HeartPulse, GitCompare, Building2, LogOut, Menu, ClipboardList, Users, ScrollText, UserCircle } from "lucide-react";
import { useState } from "react";
import Logo from "@/components/Logo";
import LangSwitch from "@/components/LangSwitch";
import { SessionProvider, useOrg } from "@/lib/session";
import { supabase } from "@/lib/supabase";

function Shell({ children }: { children: React.ReactNode }) {
  const t = useTranslations("app"); const tu = useTranslations("ui"); const org = useOrg(); const path = usePathname(); const router = useRouter(); const [open, setOpen] = useState(false);
  const admin = org.role === "admin";
  const nav = admin
    ? [["/app/admin", LayoutDashboard, "dashboard"], ["/app/admin/reports", List, "allReports"], ["/app/admin/assignments", ClipboardList, "assignments"], ["/app/admin/risk", Radar, "risk"],
       ["/app/admin/assistant", Bot, "assistant"], ["/app/admin/knowledge", BookOpen, "knowledge"], ["/app/admin/models", GitCompare, "models"], ["/app/admin/health", HeartPulse, "health"],
       ["/app/admin/audit", ScrollText, "audit"], ["/app/admin/users", Users, "users"], ["/app/admin/settings", Building2, "settings"], ["/app/notifications", Bell, "notifications"], ["/app/profile", UserCircle, "profile"]]
    : [["/app/reporter", LayoutDashboard, "dashboard"], ["/app/reporter/new", FilePlus2, "newReport"], ["/app/reporter/assistant", Bot, "assistant"], ["/app/notifications", Bell, "notifications"], ["/app/profile", UserCircle, "profile"]];
  return (
    <div className="min-h-screen lg:grid lg:grid-cols-[250px_1fr]">
      <aside className={`${open ? "block" : "hidden"} lg:block bg-slate2 border-r border-white/10 p-4 lg:sticky lg:top-0 lg:h-screen`}>
        <div className="mb-6"><Logo />{org.orgs.length > 1 ? (
          <select aria-label={tu("switchOrg")} className="input !min-h-[36px] text-xs mt-2" value={org.orgId} onChange={e => org.switchOrg(e.target.value)}>
            {org.orgs.map(o => <option key={o.id} value={o.id}>{o.name} · {o.role}</option>)}</select>) : <p className="text-xs text-paper/60 mt-1 truncate">{org.name}</p>}</div>
        <nav className="space-y-1" aria-label="App">
          {(nav as any[]).map(([href, Icon, key]) => (
            <Link key={href} href={href} onClick={() => setOpen(false)} aria-current={path === href ? "page" : undefined}
              className={`flex items-center gap-3 px-3 min-h-[44px] text-sm ${path === href ? "bg-lime text-midnight font-semibold" : "hover:bg-white/10"}`}>
              <Icon size={18} aria-hidden />{t(key)}</Link>))}
        </nav>
        <button onClick={async () => { await supabase.auth.signOut(); router.push("/"); }} className="mt-6 flex items-center gap-3 px-3 min-h-[44px] text-sm text-paper/70 hover:text-paper"><LogOut size={18} aria-hidden />{t("signout")}</button>
      </aside>
      <div>
        <header className="flex items-center justify-between px-5 h-14 border-b border-white/10">
          <button className="lg:hidden btn btn-ghost !px-2" aria-label="Menu" onClick={() => setOpen(!open)}><Menu size={20} /></button>
          <span className="text-xs uppercase tracking-wide text-paper/50 hidden lg:inline">{admin ? "Administrator" : "Reporter"}</span><LangSwitch />
        </header>
        <div className="p-5 sm:p-8 max-w-6xl">{children}</div>
      </div>
    </div>
  );
}
export default function AppLayout({ children }: { children: React.ReactNode }) {
  return <SessionProvider><Shell>{children}</Shell></SessionProvider>;
}

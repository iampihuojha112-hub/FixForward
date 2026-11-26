"use client";
import { createContext, useContext, useEffect, useState, ReactNode } from "react";
import { useRouter } from "next/navigation";
import { supabase } from "./supabase";
import { api } from "./api";

export type OrgInfo = { id: string; name: string; role: "admin" | "reporter" };
export type OrgCtx = { orgId: string; role: "admin" | "reporter"; name: string; orgs: OrgInfo[]; switchOrg: (id: string) => void };
const Ctx = createContext<OrgCtx | null>(null);
export const useOrg = () => useContext(Ctx)!;

const setLocaleCookie = (l: string) => { document.cookie = `locale=${l}; path=/; max-age=31536000; samesite=lax`; };

export function SessionProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<{ orgs: OrgInfo[]; current: string } | null>(null);
  const router = useRouter();
  useEffect(() => {
    (async () => {
      const { data } = await supabase.auth.getSession();
      if (!data.session) return router.replace("/login");
      try {
        const [m, profile] = await Promise.all([api<any[]>("/api/me/orgs"), api<any>("/api/me/profile").catch(() => null)]);
        if (!m.length) return router.replace("/onboarding");
        // the saved language follows the user across devices and sessions
        const current = document.cookie.match(/(?:^|; )locale=(\w+)/)?.[1];
        if (profile?.preferred_language && profile.preferred_language !== current) { setLocaleCookie(profile.preferred_language); router.refresh(); }
        const orgs: OrgInfo[] = m.map(x => ({ id: x.organizations.id, name: x.organizations.name, role: x.role }));
        const saved = localStorage.getItem("ff_org");
        setState({ orgs, current: (orgs.find(o => o.id === saved) ?? orgs[0]).id });
      } catch { router.replace("/login"); }
    })();
  }, [router]);
  if (!state) return <p className="p-8">…</p>;
  const cur = state.orgs.find(o => o.id === state.current)!;
  const switchOrg = (id: string) => { localStorage.setItem("ff_org", id); setState({ ...state, current: id }); router.push("/app"); };
  return <Ctx.Provider value={{ orgId: cur.id, role: cur.role, name: cur.name, orgs: state.orgs, switchOrg }}>{children}</Ctx.Provider>;
}

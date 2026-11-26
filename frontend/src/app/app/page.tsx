"use client";
import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { useOrg } from "@/lib/session";
export default function Home() {
  const org = useOrg(); const r = useRouter();
  useEffect(() => { r.replace(org.role === "admin" ? "/app/admin" : "/app/reporter"); }, [org, r]);
  return null;
}

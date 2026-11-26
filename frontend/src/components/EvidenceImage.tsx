"use client";
import { useEffect, useState } from "react";
import { useTranslations } from "next-intl";
import AnnotatedImage, { Detection } from "./AnnotatedImage";
import { supabase } from "@/lib/supabase";

/** Loads a private evidence photo through a short-lived signed URL (allowed by the storage policy only for the report's reporter or an org admin). */
export default function EvidenceImage({ path, detections }: { path: string; detections: Detection[] }) {
  const t = useTranslations("ui"); const [url, setUrl] = useState(""); const [err, setErr] = useState(false);
  useEffect(() => { supabase.storage.from("evidence").createSignedUrl(path, 3600).then(r => r.data ? setUrl(r.data.signedUrl) : setErr(true)); }, [path]);
  if (err) return <p className="text-sm text-red-400">{path.split("/").pop()}</p>;
  if (!url) return <div className="h-32 bg-white/5" aria-hidden />;
  return <AnnotatedImage src={url} detections={detections} alt={t("thumbnailAlt")} />;
}

"use client";
import { useEffect, useRef } from "react";
// 2D map of real report coordinates. Tiles come from OpenStreetMap at runtime (needs internet in the browser).
export default function HotspotMap({ points, emptyText, label }: { points: { lat: number; lng: number; title: string; priority: string }[]; emptyText: string; label: string }) {
  const el = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!el.current || !points.length) return; let map: any;
    (async () => {
      const ml = (await import("maplibre-gl")).default; await import("maplibre-gl/dist/maplibre-gl.css" as any);
      map = new ml.Map({ container: el.current!, center: [points[0].lng, points[0].lat], zoom: 14,
        style: { version: 8, sources: { osm: { type: "raster", tiles: ["https://tile.openstreetmap.org/{z}/{x}/{y}.png"], tileSize: 256, attribution: "© OpenStreetMap contributors" } }, layers: [{ id: "osm", type: "raster", source: "osm" }] } });
      const color: Record<string, string> = { low: "#38BDF8", medium: "#F59E0B", high: "#F97316", critical: "#EF4444" };
      points.forEach(p => new ml.Marker({ color: color[p.priority] ?? "#38BDF8" }).setLngLat([p.lng, p.lat]).setPopup(new ml.Popup().setText(p.title)).addTo(map));
    })();
    return () => map?.remove();
  }, [points]);
  if (!points.length) return <p className="text-paper/60 text-sm">{emptyText}</p>;
  return <div ref={el} className="h-80 w-full" role="region" aria-label={label} />;
}

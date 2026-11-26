"use client";
import { useState } from "react";
export type Detection = { label: string; confidence: number; box: [number, number, number, number] };
/** Shows an image with bounding boxes. Natural size is read from the loaded image, so callers need not know it. */
export default function AnnotatedImage({ src, detections, alt }: { src: string; detections: Detection[]; alt: string }) {
  const [dim, setDim] = useState<{ w: number; h: number } | null>(null);
  return (
    <div className="relative inline-block max-w-full">
      <img src={src} alt={alt} className="max-w-full h-auto block" onLoad={e => setDim({ w: e.currentTarget.naturalWidth, h: e.currentTarget.naturalHeight })} />
      {dim && detections.length > 0 && (
        <svg viewBox={`0 0 ${dim.w} ${dim.h}`} className="absolute inset-0 w-full h-full" aria-hidden>
          {detections.map((d, i) => (<g key={i}><rect x={d.box[0]} y={d.box[1]} width={d.box[2] - d.box[0]} height={d.box[3] - d.box[1]} fill="none" stroke="#D5FF45" strokeWidth={Math.max(2, dim.w / 300)} />
            <text x={d.box[0] + 4} y={Math.max(14, d.box[1] - 6)} fill="#D5FF45" fontSize={Math.max(12, dim.w / 40)} fontWeight="700">{d.label} {(d.confidence * 100).toFixed(0)}%</text></g>))}
        </svg>)}
    </div>
  );
}

// Original illustration of how detections are shown. Not a real model output.
export default function PhotoBoxes({ label }: { label: string }) {
  return (
    <svg viewBox="0 0 420 280" role="img" aria-label={label} className="w-full h-auto">
      <rect width="420" height="280" fill="#172A36" />
      <path d="M0 200 L420 170 L420 280 L0 280Z" fill="#101820" />
      <path d="M150 20 L168 70 L150 110 L176 170 L160 230" fill="none" stroke="#F2F5F3" strokeOpacity=".7" strokeWidth="3" />
      <rect x="132" y="40" width="70" height="150" fill="none" stroke="#D5FF45" strokeWidth="2" />
      <rect x="132" y="22" width="112" height="18" fill="#D5FF45" /><text x="138" y="35" fontSize="11" fontWeight="700" fill="#101820" fontFamily="Noto Sans,sans-serif">defect · score</text>
      <rect x="270" y="120" width="100" height="60" fill="none" stroke="#38BDF8" strokeWidth="2" strokeDasharray="5 4" />
      <text x="272" y="114" fontSize="11" fill="#38BDF8" fontFamily="Noto Sans,sans-serif">label · score</text>
    </svg>
  );
}

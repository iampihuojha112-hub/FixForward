// Original illustration: events over weeks at one place. Not real data.
export default function RiskTimeline() {
  const pts = [[40, 1], [95, 2], [180, 1], [250, 1], [290, 2], [320, 1], [350, 2]];
  return (
    <svg viewBox="0 0 400 130" role="img" aria-label="Illustration: repeated reports over eight weeks at one location" className="w-full h-auto">
      <path d="M20 90H380" stroke="#F2F5F3" strokeOpacity=".4" />
      {pts.map(([x, row], i) => <circle key={i} cx={x} cy={row === 1 ? 70 : 48} r="7" fill={x > 240 ? "#D5FF45" : "#38BDF8"} />)}
      <rect x="236" y="30" width="150" height="70" fill="none" stroke="#D5FF45" strokeDasharray="5 4" />
      <g fontSize="10" fill="#F2F5F3" fillOpacity=".7" fontFamily="Noto Sans,sans-serif"><text x="20" y="112">week 1</text><text x="340" y="112">week 8</text></g>
    </svg>
  );
}
